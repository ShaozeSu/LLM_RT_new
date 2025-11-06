import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import roc_curve, auc, confusion_matrix, classification_report
import statsmodels.api as sm
from scipy import stats
import requests
import json
from tqdm import tqdm
import os
import matplotlib as mpl
import warnings
warnings.filterwarnings('ignore')

# 设置科研风格的配色方案
plt.style.use('seaborn-v0_8-whitegrid')
colors = ["#3498db", "#e74c3c", "#2ecc71", "#f39c12", "#9b59b6", "#1abc9c"]
mpl.rcParams['axes.prop_cycle'] = mpl.cycler(color=colors)
mpl.rcParams['font.family'] = 'sans-serif'
mpl.rcParams['font.sans-serif'] = ['Arial']
mpl.rcParams['axes.linewidth'] = 1.2
mpl.rcParams['axes.labelsize'] = 12
mpl.rcParams['xtick.labelsize'] = 10
mpl.rcParams['ytick.labelsize'] = 10
mpl.rcParams['legend.fontsize'] = 10
mpl.rcParams['figure.titlesize'] = 14

# 1. 读取Excel文件
def load_data(file_path):
    """读取Excel文件中的数据"""
    try:
        df = pd.read_excel(file_path)
        print(f"成功读取数据，共{len(df)}条记录")
        return df
    except Exception as e:
        print(f"读取数据出错: {e}")
        return None

def create_improved_prompt(number, name, sex, age, ultrasound_report, location=None):
    """创建改进的提示词，包含结节位置信息，确保模型针对特定结节进行分析"""
    
    location_info = f"\n结节位置: {location}" if location else ""
    
    return f"""
    请你作为专业的放射科医生，针对以下乳腺超声检查报告中特定位置的结节进行分析和预测：
    
    患者编号: {number}
    姓名: {name}
    性别: {sex}
    年龄: {age}{location_info}
    超声报告内容:
    {ultrasound_report}
    
    重要说明：
    1. 仅针对"{location or '报告中'}"描述的结节进行分析，不要考虑其他位置的结节
    2. 请基于超声报告中的具体超声特征（如边界、形态、回声、血流等）评估BI-RADS分类和恶性概率
    
    请以严格的JSON格式提供以下信息：
    1. 患者基本信息概括（包括结节位置信息）
    2. 报告解读（分析该位置结节的超声特征及其临床意义）
    3. BI-RADS分类结果（基于超声特征，不要从原文直接提取）
    4. 恶性概率（以0-1之间的小数表示）
    5. 管理建议（包括随访、活检等治疗建议）
    
    JSON格式示例：
    {{
        "basic_information": "...",
        "report_interpretation": "...",
        "diagnosis": "BI-RADS X",
        "probability_of_malignancy": 0.XX,
        "management_recommendations": "..."
    }}
    
    只返回JSON格式内容，不要有其他解释文字。
    """

def create_detailed_analysis_prompt(number, name, sex, age, ultrasound_report):
    """创建详细分析提示词，要求逐句分析超声报告并生成恶性概率和TI-RADS分类"""
    
    return f"""
    请你作为专业的放射科医生，对以下乳腺超声检查报告进行逐句详细分析：
    
    患者编号: {number}
    姓名: {name}
    性别: {sex}
    年龄: {age}
    超声报告内容:
    {ultrasound_report}
    
    请执行以下任务:
    
    1. 对超声报告进行逐句分析，详细解释每句话的临床意义
    2. 识别报告中所有的结节和腺体，并为每个结节和腺体单独评估
    3. 提供一份总体超声报告解读和诊疗建议
    4. 为报告整体提供恶性可能性评估（0-1之间的小数）
    5. 为每个结节和腺体分别提供BI-RADS分类和恶性概率评估
    
    请以下面的JSON格式返回结果:
    
    {{
        "patient_summary": {{
            "number": "{number}",
            "name": "{name}", 
            "age": "{age}",
            "sex": "{sex}"
        }},
        "overall_analysis": {{
            "detailed_interpretation": "请提供详细的超声报告解读，需逐句分析...",
            "clinical_recommendations": "请提供具体的诊疗建议...",
            "overall_malignancy_probability": 0.XX  // 患者整体恶性概率，综合所有发现判断
        }},
        "nodules": [
            {{
                "location": "结节1的位置描述",
                "description": "结节1的特征详细描述和分析",
                "tirads": "结节1的TI-RADS分类，如'TI-RADS 4'",
                "malignancy_probability": 0.XX,  // 结节1的恶性概率，0-1之间的小数
                "recommendation": "针对结节1的具体建议"
            }},
            // 可以包含更多结节...
        ],
        "glands": [
            {{
                "location": "腺体区域描述，如'右乳外上象限'",
                "description": "腺体特征详细描述",
                "birads": "腺体的BI-RADS分类",
                "malignancy_probability": 0.XX,  // 腺体异常的恶性概率，0-1之间的小数
                "recommendation": "针对腺体的具体建议"
            }},
            // 可以包含更多腺体评估...
        ]
    }}
    
    说明:
    - 如果没有发现结节，"nodules"应为空数组
    - 如果报告中没有提及腺体或腺体正常，"glands"可为空数组
    - BI-RADS分类应基于超声特征（边界、形态、回声、血流等）
    - 报告解读应具有高可读性和临床相关性
    - 整体恶性概率应考虑所有发现，包括结节和腺体情况
    
    只返回JSON格式内容，不要有其他解释文字。
    """

def load_existing_nodules(existing_results_file):
    """从现有结果文件中加载每个患者的结节位置信息"""
    try:
        # 读取现有的结果文件
        existing_df = pd.read_excel(existing_results_file)
        
        # 创建患者编号到结节位置列表的映射
        nodules_by_patient = {}
        
        # 遍历每一行
        for _, row in existing_df.iterrows():
            patient_number = str(row.get('patient_number', ''))
            item_number = row.get('item_number')
            location = row.get('location', '')
            
            # 只处理有结节信息的行(item_number不为空)
            if pd.notna(item_number) and location:
                if patient_number not in nodules_by_patient:
                    nodules_by_patient[patient_number] = []
                
                nodules_by_patient[patient_number].append({
                    'item_number': item_number,
                    'location': location
                })
        
        print(f"从现有文件中加载了 {len(nodules_by_patient)} 位患者的结节信息")
        return nodules_by_patient
    
    except Exception as e:
        print(f"加载现有结节信息时出错: {e}")
        return {}


def load_existing_breast_findings(existing_results_file):
    """从现有结果文件中加载每个患者的结节和腺体位置信息"""
    try:
        # 读取现有的结果文件
        existing_df = pd.read_excel(existing_results_file)
        
        # 创建患者编号到结节和腺体位置列表的映射
        findings_by_patient = {}
        
        # 遍历每一行
        for _, row in existing_df.iterrows():
            patient_number = str(row.get('patient_number', ''))
            item_number = row.get('item_number')
            location = row.get('location', '')
            finding_type = row.get('type', '')  # 获取类型信息：nodule或gland
            
            # 只处理有结节或腺体信息的行(item_number不为空)
            if pd.notna(item_number) and location:
                if patient_number not in findings_by_patient:
                    findings_by_patient[patient_number] = {
                        'nodules': [],
                        'glands': []
                    }
                
                # 根据type字段分类
                if finding_type.lower() == 'nodule':
                    findings_by_patient[patient_number]['nodules'].append({
                        'item_number': item_number,
                        'location': location
                    })
                elif finding_type.lower() == 'gland':
                    findings_by_patient[patient_number]['glands'].append({
                        'item_number': item_number,
                        'location': location
                    })
        
        print(f"从现有文件中加载了 {len(findings_by_patient)} 位患者的信息")
        
        # 统计结节和腺体数量
        total_nodules = sum(len(p['nodules']) for p in findings_by_patient.values())
        total_glands = sum(len(p['glands']) for p in findings_by_patient.values())
        print(f"共加载 {total_nodules} 个结节和 {total_glands} 个腺体位置")
        
        return findings_by_patient
    
    except Exception as e:
        print(f"加载现有结节和腺体信息时出错: {e}")
        return {}
    
def create_breast_analysis_prompt_with_specific_findings(number, name, sex, age, ultrasound_report, 
                                                       specified_findings=None, evidence_text: str = ""):
    """创建乳腺超声详细分析提示词，要求仅分析指定的结节和腺体位置"""
    
    # 构建结节和腺体位置文本
    findings_text = ""
    
    if specified_findings:
        # 处理结节信息
        if specified_findings.get('nodules') and len(specified_findings['nodules']) > 0:
            findings_text += "请分析以下指定位置的结节（不要添加或删减）:\n"
            for i, nodule in enumerate(specified_findings['nodules']):
                findings_text += f"结节{i+1}: {nodule['location']}\n"
        
        # 处理腺体信息
        if specified_findings.get('glands') and len(specified_findings['glands']) > 0:
            findings_text += "\n请分析以下指定位置的腺体（不要添加或删减）:\n"
            for i, gland in enumerate(specified_findings['glands']):
                findings_text += f"腺体{i+1}: {gland['location']}\n"
    
    return f"""
    请你作为专业的放射科医生，对以下乳腺超声检查报告进行逐句详细分析：
    
    患者编号: {number}
    姓名: {name}
    性别: {sex}
    年龄: {age}
    超声报告内容:
    {ultrasound_report}

    检索到的指南证据（RAG）:
    {evidence_text}
    
    {findings_text}
    请执行以下任务:
    
    1. 对超声报告进行逐句分析，详细解释每句话的临床意义
    2. 严格按照我提供的结节和腺体位置进行分析，不要识别新的结节或腺体，也不要遗漏任何指定的位置
    3. 提供一份总体超声报告解读和诊疗建议
    4. 为报告整体提供恶性可能性评估（0-1之间的小数）
    5. 为每个指定位置的结节或腺体分别提供BI-RADS分类和恶性概率评估
    
    请以下面的JSON格式返回结果:
    
    {{
        "patient_summary": {{
            "number": "{number}",
            "name": "{name}", 
            "age": "{age}",
            "sex": "{sex}"
        }},
        "overall_analysis": {{
            "detailed_interpretation": "请提供详细的超声报告解读，需逐句分析...",
            "clinical_recommendations": "请提供具体的诊疗建议...",
            "overall_malignancy_probability": 0.XX  // 患者整体恶性概率，综合所有发现判断
        }},
        "nodules": [
            {{
                "location": "结节1的位置描述(与我提供的位置完全一致)",
                "description": "结节1的特征详细描述和分析",
                "birads": "结节1的BI-RADS分类，如'BI-RADS 4A'",
                "malignancy_probability": 0.XX,  // 结节1的恶性概率，0-1之间的小数
                "recommendation": "针对结节1的具体建议"
            }},
            // 必须包含每一个我指定的结节，不能多也不能少
        ],
        "glands": [
            {{
                "location": "腺体1的位置描述(与我提供的位置完全一致)",
                "description": "腺体1的特征详细描述和分析",
                "birads": "腺体1的BI-RADS分类，如'BI-RADS 2'",
                "malignancy_probability": 0.XX,  // 腺体1的恶性概率，0-1之间的小数
                "recommendation": "针对腺体1的具体建议"
            }},
            // 必须包含每一个我指定的腺体，不能多也不能少
        ]
    }}
    
    说明:
    - 结节和腺体列表的顺序必须与我提供的顺序一致
    - 每个结节和腺体的位置描述必须与我提供的位置描述完全一致
    - BI-RADS分类应基于乳腺超声特征（边界、形态、回声、血流等）
    - 乳腺结节和腺体使用BI-RADS分类（1-6级），不是TI-RADS
    - BI-RADS 1-3级通常为良性，BI-RADS 4级为可疑（4A低度，4B中度，4C高度），BI-RADS 5级为高度怀疑恶性
    
    只返回JSON格式内容，不要有其他解释文字。
    """

def create_detailed_analysis_prompt_with_specific_nodules(number, name, sex, age, ultrasound_report, specified_nodules):
    """创建详细分析提示词，要求仅分析指定的结节和腺体位置"""
    
    # 构建结节位置文本
    nodules_text = ""
    if specified_nodules and len(specified_nodules) > 0:
        nodules_text = "请仅分析以下指定位置的结节（不要添加或删减结节）:\n"
        for i, nodule in enumerate(specified_nodules):
            nodules_text += f"{i+1}. {nodule['location']}\n"
    
    return f"""
    请你作为专业的放射科医生，对以下甲状腺超声检查报告进行逐句详细分析：
    
    患者编号: {number}
    姓名: {name}
    性别: {sex}
    年龄: {age}
    超声报告内容:
    {ultrasound_report}
    
    {nodules_text}
    请执行以下任务:
    
    1. 对超声报告进行逐句分析，详细解释每句话的临床意义
    2. 严格按照我提供的结节位置进行分析，不要识别新的结节，也不要遗漏任何指定的结节
    3. 提供一份总体超声报告解读和诊疗建议
    4. 为报告整体提供恶性可能性评估（0-1之间的小数）
    5. 为每个指定位置的结节分别提供TI-RADS分类(1-5级)和恶性概率评估
    
    请以下面的JSON格式返回结果:
    
    {{
        "patient_summary": {{
            "number": "{number}",
            "name": "{name}", 
            "age": "{age}",
            "sex": "{sex}"
        }},
        "overall_analysis": {{
            "detailed_interpretation": "请提供详细的超声报告解读，需逐句分析...",
            "clinical_recommendations": "请提供具体的诊疗建议...",
            "overall_malignancy_probability": 0.XX  // 患者整体恶性概率，综合所有发现判断
        }},
        "nodules": [
            {{
                "location": "结节1的位置描述(与我提供的位置完全一致)",
                "description": "结节1的特征详细描述和分析",
                "tirads": "结节1的TI-RADS分类，如'TI-RADS 4'",
                "malignancy_probability": 0.XX,  // 结节1的恶性概率，0-1之间的小数
                "recommendation": "针对结节1的具体建议"
            }},
            // 必须包含每一个我指定的结节，不能多也不能少
        ]
    }}
    
    说明:
    - 结节列表的顺序必须与我提供的顺序一致
    - 每个结节的位置描述必须与我提供的位置描述完全一致
    - TI-RADS分类应基于甲状腺超声特征（回声、形态、边界、钙化、血流等）
    - 分类标准参考ACR TI-RADS或欧洲TI-RADS标准
    - TI-RADS 1-2级通常为良性，TI-RADS 3级为低风险，TI-RADS 4级为中度风险，TI-RADS 5级为高风险
    
    只返回JSON格式内容，不要有其他解释文字。
    """

# 2. 调用大语言模型API进行预测
# 添加这些导入
import time
import random
from requests.exceptions import Timeout, ConnectionError, RequestException

# 修改 DeepSeek API 调用函数，添加重试逻辑
def call_deepseek_api(number, name, sex, age, ultrasound_report, api_key, model_name="deepseek-ai/deepseek-v3", 
                     specified_findings=None, max_retries=6, initial_timeout=30, backoff_factor=1.5, evidence_text: str = ""):
    """调用SiliconFlow API使用DeepSeek-V3模型进行甲状腺超声报告详细解读，带有重试逻辑"""
    # SiliconFlow API URL
    url = "https://api.siliconflow.cn/v1/chat/completions"
    
    # 使用详细分析提示词
    # 使用详细分析提示词，加入指定结节信息
    prompt = create_breast_analysis_prompt_with_specific_findings(
        number, name, sex, age, ultrasound_report, specified_findings)
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    
    data = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4000,
        "temperature": 0.3  # 降低温度以获得更确定的输出
    }
    
    current_timeout = initial_timeout
    
    for attempt in range(max_retries):
        try:
            # 记录尝试次数
            if attempt > 0:
                print(f"患者{number}的第{attempt+1}次尝试，超时设置为{current_timeout}秒")
                
            # 使用超时参数
            response = requests.post(url, headers=headers, json=data, timeout=current_timeout)
            response.raise_for_status()
            content = response.json()['choices'][0]['message']['content']
            
            # 提取JSON内容
            import re
            json_match = re.search(r'({.*})', content, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
                result = json.loads(json_str)
            else:
                result = json.loads(content)  # 尝试直接解析整个内容
                
            # 确保结果中包含整体恶性概率字段
            if 'overall_analysis' in result and 'overall_malignancy_probability' not in result['overall_analysis']:
                # 如果模型没有返回整体恶性概率，计算一个基于结节的加权平均值
                nodules = result.get('nodules', [])
                if nodules:
                    total_prob = sum(float(n.get('malignancy_probability', 0)) for n in nodules)
                    avg_prob = total_prob / len(nodules)
                    result['overall_analysis']['overall_malignancy_probability'] = avg_prob
                else:
                    # 如果没有结节，则使用默认值
                    result['overall_analysis']['overall_malignancy_probability'] = 0.01
            
            return result
            
        except (Timeout, ConnectionError) as e:
            # 超时或连接错误，可以重试
            print(f"API超时或连接错误 (患者ID: {number}, 尝试 {attempt+1}/{max_retries}): {e}")
            
            if attempt < max_retries - 1:
                # 指数退避策略，增加等待时间
                wait_time = (backoff_factor ** attempt) * (1 + random.random())
                print(f"等待 {wait_time:.1f} 秒后重试...")
                time.sleep(wait_time)
                
                # 增加下一次尝试的超时时间
                current_timeout = current_timeout * backoff_factor
            else:
                print(f"达到最大重试次数，无法处理患者 {number}")
                return None
                
        except json.JSONDecodeError as e:
            # JSON解析错误，可能是返回的不是有效JSON格式
            print(f"JSON解析错误 (患者ID: {number}): {e}")
            print(f"尝试 {attempt+1}/{max_retries}")
            
            if attempt < max_retries - 1:
                wait_time = (backoff_factor ** attempt) * (1 + random.random())
                print(f"等待 {wait_time:.1f} 秒后重试...")
                time.sleep(wait_time)
            else:
                print(f"达到最大重试次数，无法处理患者 {number}")
                return None
                
        except Exception as e:
            # 其他错误
            print(f"API调用出错 (患者ID: {number}): {e}")
            print(f"尝试 {attempt+1}/{max_retries}")
            
            if attempt < max_retries - 1:
                wait_time = (backoff_factor ** attempt) * (1 + random.random())
                print(f"等待 {wait_time:.1f} 秒后重试...")
                time.sleep(wait_time)
            else:
                print(f"达到最大重试次数，无法处理患者 {number}")
                return None
    
    return None

def call_llm_api(number, name, sex, age, ultrasound_report, api_key, model_name="claude-3-5-sonnet-20241022", 
                specified_findings=None, max_retries=6, initial_timeout=30, backoff_factor=1.5, evidence_text: str = ""):
    """调用Claude API进行乳腺超声报告详细解读，带有重试逻辑"""
    # Anthropic Claude API URL
    url = "https://api.anthropic.com/v1/messages"
    
    # 使用详细分析提示词
    prompt = create_breast_analysis_prompt_with_specific_findings(number, name, sex, age, ultrasound_report, specified_findings, evidence_text)
    
    headers = {
        "Content-Type": "application/json",
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01"
    }
    
    data = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4000
    }
    
    current_timeout = initial_timeout
    
    for attempt in range(max_retries):
        try:
            # 记录尝试次数
            if attempt > 0:
                print(f"患者{number}的第{attempt+1}次尝试，超时设置为{current_timeout}秒")
                
            # 使用超时参数
            response = requests.post(url, headers=headers, json=data, timeout=current_timeout)
            response.raise_for_status()
            content = response.json()['content'][0]['text']
            
            # 提取JSON内容
            result = json.loads(content)
            # 确保结果中包含整体恶性概率字段
            if 'overall_analysis' in result and 'overall_malignancy_probability' not in result['overall_analysis']:
                # 如果模型没有返回整体恶性概率，计算一个基于结节的加权平均值
                nodules = result.get('nodules', [])
                if nodules:
                    total_prob = sum(float(n.get('malignancy_probability', 0)) for n in nodules)
                    avg_prob = total_prob / len(nodules)
                    result['overall_analysis']['overall_malignancy_probability'] = avg_prob
                else:
                    # 如果没有结节，则使用默认值
                    result['overall_analysis']['overall_malignancy_probability'] = 0.01

            return result
            
        except (Timeout, ConnectionError) as e:
            # 超时或连接错误，可以重试
            print(f"API超时或连接错误 (患者ID: {number}, 尝试 {attempt+1}/{max_retries}): {e}")
            
            if attempt < max_retries - 1:
                wait_time = (backoff_factor ** attempt) * (1 + random.random())
                print(f"等待 {wait_time:.1f} 秒后重试...")
                time.sleep(wait_time)
                current_timeout = current_timeout * backoff_factor
            else:
                print(f"达到最大重试次数，无法处理患者 {number}")
                return None
                
        except json.JSONDecodeError as e:
            # JSON解析错误
            print(f"JSON解析错误 (患者ID: {number}): {e}")
            print(f"尝试 {attempt+1}/{max_retries}")
            
            if attempt < max_retries - 1:
                wait_time = (backoff_factor ** attempt) * (1 + random.random())
                print(f"等待 {wait_time:.1f} 秒后重试...")
                time.sleep(wait_time)
            else:
                print(f"达到最大重试次数，无法处理患者 {number}")
                return None
                
        except Exception as e:
            # 其他错误
            print(f"API调用出错 (患者ID: {number}): {e}")
            print(f"尝试 {attempt+1}/{max_retries}")
            
            if attempt < max_retries - 1:
                wait_time = (backoff_factor ** attempt) * (1 + random.random())
                print(f"等待 {wait_time:.1f} 秒后重试...")
                time.sleep(wait_time)
            else:
                print(f"达到最大重试次数，无法处理患者 {number}")
                return None
    
    return None
    
def call_openai_api(number, name, sex, age, ultrasound_report, api_key, model_name="gpt-4o", 
                   specified_findings=None, max_retries=6, initial_timeout=30, backoff_factor=1.5):
    """调用OpenAI API使用GPT-4o模型进行乳腺超声报告详细解读，带有重试逻辑"""
    # OpenAI API URL
    url = "https://api.openai.com/v1/chat/completions"
    
    # 使用详细分析提示词
    prompt = create_breast_analysis_prompt_with_specific_findings(number, name, sex, age, ultrasound_report, specified_findings, evidence_text)
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    
    data = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4000,
        "temperature": 0.3
    }
    
    current_timeout = initial_timeout
    
    for attempt in range(max_retries):
        try:
            # 记录尝试次数
            if attempt > 0:
                print(f"患者{number}的第{attempt+1}次尝试，超时设置为{current_timeout}秒")
                
            # 使用超时参数
            response = requests.post(url, headers=headers, json=data, timeout=current_timeout)
            response.raise_for_status()
            content = response.json()['choices'][0]['message']['content']
            
            # 提取JSON内容
            import re
            json_match = re.search(r'({.*})', content, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
                result = json.loads(json_str)
            else:
                result = json.loads(content)  # 尝试直接解析整个内容
                
            # 确保结果中包含整体恶性概率字段
            if 'overall_analysis' in result and 'overall_malignancy_probability' not in result['overall_analysis']:
                # 如果模型没有返回整体恶性概率，计算一个基于结节的加权平均值
                nodules = result.get('nodules', [])
                if nodules:
                    total_prob = sum(float(n.get('malignancy_probability', 0)) for n in nodules)
                    avg_prob = total_prob / len(nodules)
                    result['overall_analysis']['overall_malignancy_probability'] = avg_prob
                else:
                    # 如果没有结节，则使用默认值
                    result['overall_analysis']['overall_malignancy_probability'] = 0.01
            
            return result
            
        except (Timeout, ConnectionError) as e:
            # 超时或连接错误，可以重试
            print(f"API超时或连接错误 (患者ID: {number}, 尝试 {attempt+1}/{max_retries}): {e}")
            
            if attempt < max_retries - 1:
                wait_time = (backoff_factor ** attempt) * (1 + random.random())
                print(f"等待 {wait_time:.1f} 秒后重试...")
                time.sleep(wait_time)
                current_timeout = current_timeout * backoff_factor
            else:
                print(f"达到最大重试次数，无法处理患者 {number}")
                return None
                
        except json.JSONDecodeError as e:
            # JSON解析错误
            print(f"JSON解析错误 (患者ID: {number}): {e}")
            print(f"尝试 {attempt+1}/{max_retries}")
            
            if attempt < max_retries - 1:
                wait_time = (backoff_factor ** attempt) * (1 + random.random())
                print(f"等待 {wait_time:.1f} 秒后重试...")
                time.sleep(wait_time)
            else:
                print(f"达到最大重试次数，无法处理患者 {number}")
                return None
                
        except Exception as e:
            # 其他错误
            print(f"API调用出错 (患者ID: {number}): {e}")
            print(f"尝试 {attempt+1}/{max_retries}")
            
            if attempt < max_retries - 1:
                wait_time = (backoff_factor ** attempt) * (1 + random.random())
                print(f"等待 {wait_time:.1f} 秒后重试...")
                time.sleep(wait_time)
            else:
                print(f"达到最大重试次数，无法处理患者 {number}")
                return None
    
    return None
    
def process_data_with_detailed_analysis(df, api_key, save_path=None, api_type="claude", 
                                      deepseek_api_key=None, deepseek_model="deepseek-ai/deepseek-v3",
                                      openai_api_key=None, openai_model="gpt-4o",
                                      checkpoint_path=None, existing_results_file=None):
    """对每一行数据调用LLM API进行详细分析并保存结果到单个Excel文件中，支持断点恢复"""
    
    # 打印DataFrame的列名，以便调试
    print("可用的列名:", df.columns.tolist())

    # 加载现有结果文件中的结节和腺体信息
    existing_findings = {}
    if existing_results_file and os.path.exists(existing_results_file):
        existing_findings = load_existing_breast_findings(existing_results_file)
        print(f"从现有文件中加载了 {len(existing_findings)} 位患者的信息")

    
    # 列名映射，根据实际情况调整
    id_columns = ['number', 'patient_id', 'id', '编号', '案例编号', 'patient_number', 'case_id']
    name_columns = ['name', 'patient_name', '姓名', '患者姓名']
    sex_columns = ['sex', 'gender', '性别']
    age_columns = ['age', '年龄']
    report_columns = ['Ultrasound report', 'ultrasound_report', 'report', '超声报告', '检查报告']
    diagnosis_columns = ['diagnosis', 'Ultrasound diagnosis', '超声诊断', '诊断']
    
    # 找到实际存在的列名
    id_col = next((col for col in id_columns if col in df.columns), None)
    name_col = next((col for col in name_columns if col in df.columns), None)
    sex_col = next((col for col in sex_columns if col in df.columns), None)
    age_col = next((col for col in age_columns if col in df.columns), None)
    report_col = next((col for col in report_columns if col in df.columns), None)
    diagnosis_col = next((col for col in diagnosis_columns if col in df.columns), None)
    
    # 验证必要的列是否存在
    if not report_col:
        print("错误: 在数据中找不到超声报告列")
        return None
    
    # 创建结果DataFrame，包含所有需要的列
    results_df = pd.DataFrame(columns=[
        'patient_number', 'name', 'age', 'sex', 'overall_malignancy_probability',
        'original_diagnosis', 'original_report',
        'detailed_interpretation', 'clinical_recommendations',
        # 以下是结节/腺体特定列
        'item_number', 'type', 'location', 'description',
        'birads', 'malignancy_probability', 'recommendation'
    ])
    
    
    # 检查是否需要从断点恢复
    processed_patients = set()
    row_index = 0
    if checkpoint_path and os.path.exists(checkpoint_path):
        try:
            # 加载之前处理的结果
            results_df = pd.read_excel(checkpoint_path)
            print(f"从断点恢复，已加载 {len(results_df)} 行数据")
            
            # 获取已处理的患者ID
            processed_patients = set(results_df['patient_number'].unique())
            row_index = len(results_df)
            
            print(f"已处理 {len(processed_patients)} 名患者")
        except Exception as e:
            print(f"加载断点数据失败: {e}")
            # 如果加载失败，创建一个新的DataFrame
            results_df = pd.DataFrame(columns=[
                'patient_number', 'name', 'age', 'sex', 'overall_malignancy_probability',
                'original_diagnosis', 'original_report',
                'detailed_interpretation', 'clinical_recommendations',
                'item_number', 'location', 'description',
                'tirads', 'malignancy_probability', 'recommendation'
            ])
    
    # 使用tqdm显示进度
    for idx in tqdm(range(len(df))):
        # 获取数据，使用安全的获取方式
        number = str(idx + 1)  # 默认使用行号+1作为患者编号
        if id_col:
            number = str(df.loc[idx, id_col]) if pd.notna(df.loc[idx, id_col]) else str(idx + 1)
        
        # 如果该患者已经处理过，跳过
        if number in processed_patients:
            print(f"跳过已处理的患者 {number}")
            continue
            
        name = "未知"  # 默认名称
        if name_col:
            name = str(df.loc[idx, name_col]) if pd.notna(df.loc[idx, name_col]) else "未知"
            
        sex = "未知"  # 默认性别
        if sex_col:
            sex = str(df.loc[idx, sex_col]) if pd.notna(df.loc[idx, sex_col]) else "未知"
            
        age = "未知"  # 默认年龄
        if age_col:
            age = str(df.loc[idx, age_col]) if pd.notna(df.loc[idx, age_col]) else "未知"
        
        # 获取原始诊断
        original_diagnosis = ""
        if diagnosis_col and pd.notna(df.loc[idx, diagnosis_col]):
            original_diagnosis = str(df.loc[idx, diagnosis_col])
            
        # 超声报告是必需的
        if pd.isna(df.loc[idx, report_col]):
            print(f"跳过行 {idx+1}: 超声报告为空")
            continue
        
        ultrasound_report = str(df.loc[idx, report_col])
        
        print(f"\n正在处理患者 {number} ({idx+1}/{len(df)})")
        
        # 组装RAG证据
        try:
            evidence_list = retrieve_evidence(original_diagnosis, ultrasound_report, organ="BREAST", top_k=5)
            evidence_text = format_evidence_block(evidence_list)
        except Exception:
            evidence_text = ""

        # 根据API类型调用不同的函数（带RAG证据）
        result = None
        max_api_attempts = 5  # 整体API调用的最大尝试次数

        # 获取该患者的已知结节和腺体
        patient_findings = existing_findings.get(str(number), None)
        if patient_findings:
            nodule_count = len(patient_findings.get('nodules', []))
            gland_count = len(patient_findings.get('glands', []))
            print(f"患者 {number} 在现有文件中有 {nodule_count} 个结节和 {gland_count} 个腺体")
        else:
            print(f"警告: 患者 {number} 在现有文件中没有找到结节和腺体信息")
        
        # API调用部分
        for api_attempt in range(max_api_attempts):
            try:
                if api_type.lower() == "claude":
                    result = call_llm_api(number, name, sex, age, ultrasound_report, api_key, 
                                         specified_findings=patient_findings, evidence_text=evidence_text)
                elif api_type.lower() == "deepseek":
                    result = call_deepseek_api(number, name, sex, age, ultrasound_report, 
                                             deepseek_api_key or api_key, deepseek_model,
                                             specified_findings=patient_findings, evidence_text=evidence_text)
                elif api_type.lower() == "openai":
                    result = call_openai_api(number, name, sex, age, ultrasound_report,
                                           openai_api_key or api_key, openai_model,
                                           specified_findings=patient_findings, evidence_text=evidence_text)

                
                # 如果成功获取结果，跳出尝试循环
                if result:
                    break
                    
            except Exception as e:
                print(f"API调用异常 (患者ID: {number}, 尝试 {api_attempt+1}/{max_api_attempts}): {e}")
                if api_attempt < max_api_attempts - 1:
                    wait_time = 10 * (api_attempt + 1)  # 逐渐增加等待时间
                    print(f"等待 {wait_time} 秒后重试整个API调用...")
                    time.sleep(wait_time)
                else:
                    print(f"达到API调用最大尝试次数，无法处理患者 {number}")
        
        # 如果没有结果，记录失败并继续下一个
        if not result:
            print(f"警告: 无法获取患者 {number} 的分析结果，记录失败并继续")
            # 记录失败情况
            failed_info = {
                'patient_number': number,
                'name': name,
                'age': age,
                'sex': sex,
                'original_diagnosis': original_diagnosis,
                'original_report': ultrasound_report,
                'detailed_interpretation': "API调用失败",
                'clinical_recommendations': "API调用失败"
            }
            results_df.loc[row_index] = pd.Series(failed_info)
            row_index += 1
            
            # 将该患者添加到已处理集合
            processed_patients.add(number)
            
            # 保存中间结果
            if checkpoint_path:
                results_df.to_excel(checkpoint_path, index=False)
            continue
        
        # 处理结果部分需要修改，处理结节和腺体信息
        try:
            # 提取结节和腺体信息
            nodules = result.get('nodules', [])
            glands = result.get('glands', [])
            
            # 获取整体恶性概率
            overall_malignancy_prob = result.get('overall_analysis', {}).get('overall_malignancy_probability', np.nan)
            
            # 1. 添加患者主行（包含基本信息、整体恶性概率和整体解读）
            patient_info = {
                'patient_number': number,
                'name': name,
                'age': age,
                'sex': sex,
                'overall_malignancy_probability': float(overall_malignancy_prob) if isinstance(overall_malignancy_prob, (int, float)) or (isinstance(overall_malignancy_prob, str) and overall_malignancy_prob.replace('.', '', 1).isdigit()) else np.nan,
                'original_diagnosis': original_diagnosis,
                'original_report': ultrasound_report,
                'detailed_interpretation': result.get('overall_analysis', {}).get('detailed_interpretation', ''),
                'clinical_recommendations': result.get('overall_analysis', {}).get('clinical_recommendations', '')
            }
            
            # 将患者信息添加到DataFrame
            results_df.loc[row_index] = pd.Series(patient_info)
            row_index += 1
            
            # 2. 添加该患者的各个结节信息（每个结节一行）
            for i, nodule in enumerate(nodules):
                nodule_info = {
                    'patient_number': number,  # 重复患者编号，便于识别
                    'item_number': i + 1,
                    'type': 'nodule',  # 标记为结节
                    'location': nodule.get('location', ''),
                    'description': nodule.get('description', ''),
                    'birads': nodule.get('birads', ''),  # 使用birads
                    'malignancy_probability': float(nodule.get('malignancy_probability', np.nan)),
                    'recommendation': nodule.get('recommendation', '')
                }
                
                # 将结节信息添加到DataFrame
                results_df.loc[row_index] = pd.Series(nodule_info)
                row_index += 1
            
            # 3. 添加该患者的各个腺体信息（每个腺体一行）
            for i, gland in enumerate(glands):
                gland_info = {
                    'patient_number': number,  # 重复患者编号，便于识别
                    'item_number': i + 1,  # 腺体编号从1开始
                    'type': 'gland',  # 标记为腺体
                    'location': gland.get('location', ''),
                    'description': gland.get('description', ''),
                    'birads': gland.get('birads', ''),
                    'malignancy_probability': float(gland.get('malignancy_probability', np.nan)),
                    'recommendation': gland.get('recommendation', '')
                }
                
                # 将腺体信息添加到DataFrame
                results_df.loc[row_index] = pd.Series(gland_info)
                row_index += 1
            
            # 将该患者添加到已处理集合
            processed_patients.add(number)
            
            # 每处理完一个患者就保存中间结果以支持断点恢复
            if checkpoint_path:
                results_df.to_excel(checkpoint_path, index=False)
                
            # 每5个患者保存一次最终结果
            if len(processed_patients) % 5 == 0 and save_path:
                results_df.to_excel(save_path, index=False)
                print(f"已保存中间结果，当前已处理 {len(processed_patients)} 名患者")
                
        except Exception as e:
            print(f"处理结果时出错 (行 {idx+1}): {e}")
            import traceback
            traceback.print_exc()
            print(f"结果内容: {result}")
            
            # 即使处理出错，也记录到已处理集合中，避免重复尝试
            processed_patients.add(number)
            
            # 保存中间结果
            if checkpoint_path:
                results_df.to_excel(checkpoint_path, index=False)
    
    # 最终保存
    if save_path:
        results_df.to_excel(save_path, index=False)
        print(f"分析结果已保存至: {save_path}")
    
    return results_df


def process_data_with_llm(df, api_key, save_path=None, api_type="claude", 
                         deepseek_api_key=None, deepseek_model="deepseek-ai/deepseek-v3",
                         openai_api_key=None, openai_model="gpt-4o"):
    """对每一行数据调用LLM API并保存结果
    
    参数:
    - api_type: 使用的API类型，可以是"claude"、"deepseek"或"openai"
    - deepseek_api_key: 当api_type为"deepseek"时使用的API密钥
    - deepseek_model: 当api_type为"deepseek"时使用的模型
    - openai_api_key: 当api_type为"openai"时使用的API密钥
    - openai_model: 当api_type为"openai"时使用的模型
    """
    # 打印DataFrame的列名，以便调试
    print("可用的列名:", df.columns.tolist())
    
    # 列名映射，根据实际情况调整
    # 假设患者ID可能叫"number"、"id"、"案例编号"等不同名称
    id_columns = ['number', 'patient_id', 'id', '编号', '案例编号', 'patient_number', 'case_id']
    name_columns = ['name', 'patient_name', '姓名', '患者姓名']
    sex_columns = ['sex', 'gender', '性别']
    age_columns = ['age', '年龄']
    report_columns = ['Ultrasound report', 'ultrasound_report', 'report', '超声报告', '检查报告']
    location_columns = ['location', 'nodule_location', '结节位置', '位置']
    
    # 找到实际存在的列名
    id_col = next((col for col in id_columns if col in df.columns), None)
    name_col = next((col for col in name_columns if col in df.columns), None)
    sex_col = next((col for col in sex_columns if col in df.columns), None)
    age_col = next((col for col in age_columns if col in df.columns), None)
    report_col = next((col for col in report_columns if col in df.columns), None)
    location_col = next((col for col in location_columns if col in df.columns), None)
    
    # 验证必要的列是否存在
    if not report_col:
        print("错误: 在数据中找不到超声报告列")
        return df
    
    # 创建新列
    if 'basic_information' not in df.columns:
        df['basic_information'] = None
    if 'report_interpretation' not in df.columns:
        df['report_interpretation'] = None
    if 'llm_diagnosis' not in df.columns:
        df['llm_diagnosis'] = None
    if 'probability_of_malignancy' not in df.columns:
        df['probability_of_malignancy'] = None
    if 'management_recommendations' not in df.columns:
        df['management_recommendations'] = None
    
    # 使用tqdm显示进度
    for idx in tqdm(range(len(df))):
        # 如果已经有预测结果，跳过
        if pd.notna(df.loc[idx, 'basic_information']):
            continue
            
        # 获取数据，使用安全的获取方式
        number = str(idx + 1)  # 默认使用行号+1作为患者编号
        if id_col:
            number = str(df.loc[idx, id_col]) if pd.notna(df.loc[idx, id_col]) else str(idx + 1)
            
        name = "未知"  # 默认名称
        if name_col:
            name = str(df.loc[idx, name_col]) if pd.notna(df.loc[idx, name_col]) else "未知"
            
        sex = "未知"  # 默认性别
        if sex_col:
            sex = str(df.loc[idx, sex_col]) if pd.notna(df.loc[idx, sex_col]) else "未知"
            
        age = "未知"  # 默认年龄
        if age_col:
            age = str(df.loc[idx, age_col]) if pd.notna(df.loc[idx, age_col]) else "未知"
        
        # 获取结节位置信息
        location = None
        if location_col and pd.notna(df.loc[idx, location_col]):
            location = str(df.loc[idx, location_col])
            
        # 超声报告是必需的
        if pd.isna(df.loc[idx, report_col]):
            print(f"跳过行 {idx+1}: 超声报告为空")
            continue
        
        ultrasound_report = str(df.loc[idx, report_col])
        
        # 根据API类型调用不同的函数
        result = None
        if api_type.lower() == "claude":
            result = call_llm_api(number, name, sex, age, ultrasound_report, api_key, location)
        elif api_type.lower() == "deepseek":
            result = call_deepseek_api(number, name, sex, age, ultrasound_report, 
                                      deepseek_api_key or api_key, location, deepseek_model)
        elif api_type.lower() == "openai":
            result = call_openai_api(number, name, sex, age, ultrasound_report,
                                     openai_api_key or api_key, location, openai_model)
        else:
            print(f"不支持的API类型: {api_type}")
            continue
        
        if result:
            try:
                # 安全地更新DataFrame - 确保每个值都是适当的标量
                df.at[idx, 'basic_information'] = str(result.get('basic_information', ''))
                df.at[idx, 'report_interpretation'] = str(result.get('report_interpretation', ''))
                df.at[idx, 'llm_diagnosis'] = str(result.get('diagnosis', ''))
                
                # 将概率值转换为浮点数
                prob_value = result.get('probability_of_malignancy', np.nan)
                if isinstance(prob_value, (int, float)):
                    df.at[idx, 'probability_of_malignancy'] = float(prob_value)
                elif isinstance(prob_value, str):
                    try:
                        df.at[idx, 'probability_of_malignancy'] = float(prob_value)
                    except ValueError:
                        df.at[idx, 'probability_of_malignancy'] = np.nan
                else:
                    df.at[idx, 'probability_of_malignancy'] = np.nan
                    
                df.at[idx, 'management_recommendations'] = str(result.get('management_recommendations', ''))
                
                # 每10条保存一次
                if idx % 10 == 0 and save_path:
                    df.to_excel(save_path, index=False)
                    
            except Exception as e:
                print(f"处理结果时出错 (行 {idx+1}): {e}")
                print(f"结果内容: {result}")
    
    # 最终保存
    if save_path:
        df.to_excel(save_path, index=False)
    
    return df

# 4. 从诊断结果中提取BI-RADS评级
def extract_birads(diagnosis_text):
    """从诊断文本中提取BI-RADS评级"""
    if pd.isna(diagnosis_text):
        return np.nan
    
    # 尝试提取BI-RADS分类
    import re
    pattern = r'BI-RADS\s*(\d[a-c]?)'
    match = re.search(pattern, diagnosis_text, re.IGNORECASE)
    if match:
        return match.group(1)
    return np.nan

# 5. 统计分析函数
def analyze_performance(df, output_dir='output_figures'):
    """对模型预测结果进行统计分析"""
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        
    # 提取实际BI-RADS分类和预测分类
    df['actual_birads'] = df['Ultrasound diagnosis'].apply(extract_birads)
    df['predicted_birads'] = df['llm_diagnosis'].apply(extract_birads)
    
    # 将BI-RADS评级转换为严重程度级别 (数值越大越严重)
    birads_severity = {
        '1': 1, 
        '2': 2, 
        '3': 3, 
        '4': 4, '4a': 4.1, '4b': 4.2, '4c': 4.3,
        '5': 5, 
        '6': 6
    }
    
    # 转换BI-RADS评级为严重程度
    df['actual_severity'] = df['actual_birads'].map(lambda x: birads_severity.get(x, np.nan))
    df['predicted_severity'] = df['predicted_birads'].map(lambda x: birads_severity.get(x, np.nan))
    
    # 去除缺失值
    df_complete = df.dropna(subset=['Label', 'probability_of_malignancy', 'actual_birads', 'predicted_birads'])
    
    # 1. ROC分析 - 预测恶性概率与实际标签的比较
    fpr, tpr, thresholds = roc_curve(df_complete['Label'], df_complete['probability_of_malignancy'])
    roc_auc = auc(fpr, tpr)
    
    # 使用DeLong方法计算AUC的置信区间
    # 由于DeLong检验需要特定库，这里使用Bootstrap方法作为替代
    n_bootstraps = 1000
    rng = np.random.RandomState(42)
    bootstrapped_aucs = []
    
    for i in range(n_bootstraps):
        indices = rng.randint(0, len(df_complete), len(df_complete))
        if len(np.unique(df_complete['Label'].iloc[indices])) < 2:
            continue
        fpr, tpr, _ = roc_curve(df_complete['Label'].iloc[indices], df_complete['probability_of_malignancy'].iloc[indices])
        bootstrapped_aucs.append(auc(fpr, tpr))
    
    auc_ci = np.percentile(bootstrapped_aucs, [2.5, 97.5])
    
    # 绘制ROC曲线
    plt.figure(figsize=(10, 8))
    plt.plot(fpr, tpr, color=colors[0], lw=2, 
             label=f'ROC curve (AUC = {roc_auc:.3f}, 95% CI: {auc_ci[0]:.3f}-{auc_ci[1]:.3f})')
    plt.plot([0, 1], [0, 1], color='gray', lw=1, linestyle='--')
    plt.xlim([0.0, 1.0])
    plt.ylim([0.0, 1.05])
    plt.xlabel('False Positive Rate')
    plt.ylabel('True Positive Rate')
    plt.title('Receiver Operating Characteristic (ROC) Curve', fontweight='bold')
    plt.legend(loc="lower right")
    plt.grid(True, alpha=0.3)
    
    # 使用seaborn改善美观度
    sns.despine(left=False, bottom=False)
    plt.tight_layout()
    plt.savefig(f'{output_dir}/roc_curve.png', dpi=300, bbox_inches='tight')
    plt.savefig(f'{output_dir}/roc_curve.svg', format='svg', bbox_inches='tight')
    plt.close()
    
    # 2. BI-RADS分类准确性分析
    # 创建实际vs预测的混淆矩阵
    birads_categories = sorted(list(set(df_complete['actual_birads'].tolist() + df_complete['predicted_birads'].tolist())))
    cm = pd.crosstab(df_complete['actual_birads'], df_complete['predicted_birads'], 
                      rownames=['Actual'], colnames=['Predicted'])
    
    # 添加缺失的类别
    for cat in birads_categories:
        if cat not in cm.index:
            cm.loc[cat] = 0
        if cat not in cm.columns:
            cm[cat] = 0
    
    # 按照BI-RADS评级排序
    cm = cm.reindex(sorted(cm.index, key=lambda x: birads_severity.get(x, 0))).reindex(
        sorted(cm.columns, key=lambda x: birads_severity.get(x, 0)), axis=1)
    
    # 计算总体准确率
    correct_predictions = sum(df_complete['actual_birads'] == df_complete['predicted_birads'])
    total_predictions = len(df_complete)
    overall_accuracy = correct_predictions / total_predictions if total_predictions > 0 else 0
    
    # 绘制混淆矩阵热图
    plt.figure(figsize=(12, 10))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', linewidths=0.5)
    plt.title(f'BI-RADS Classification Confusion Matrix\nOverall Accuracy: {overall_accuracy:.2%}', fontweight='bold')
    plt.tight_layout()
    plt.savefig(f'{output_dir}/birads_confusion_matrix.png', dpi=300, bbox_inches='tight')
    plt.savefig(f'{output_dir}/birads_confusion_matrix.svg', format='svg', bbox_inches='tight')
    plt.close()
    
    # 3. 各BI-RADS分类的准确性分析
    birads_accuracy = {}
    for birads in birads_categories:
        subset = df_complete[df_complete['actual_birads'] == birads]
        if len(subset) > 0:
            correct = sum(subset['actual_birads'] == subset['predicted_birads'])
            accuracy = correct / len(subset)
            birads_accuracy[birads] = accuracy
    
    # 绘制各BI-RADS分类的准确率柱状图
    plt.figure(figsize=(12, 8))
    bars = plt.bar(birads_accuracy.keys(), birads_accuracy.values(), color=colors)
    
    # 在柱状图上标注准确率值
    for bar in bars:
        height = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2., height + 0.02,
                 f'{height:.2%}', ha='center', va='bottom', fontsize=10)
    
    plt.ylim(0, 1.1)
    plt.xlabel('BI-RADS Classification')
    plt.ylabel('Accuracy Rate')
    plt.title('Accuracy Rate by BI-RADS Classification', fontweight='bold')
    plt.grid(axis='y', alpha=0.3)
    sns.despine(left=False, bottom=False)
    plt.tight_layout()
    plt.savefig(f'{output_dir}/birads_accuracy_rates.png', dpi=300, bbox_inches='tight')
    plt.savefig(f'{output_dir}/birads_accuracy_rates.svg', format='svg', bbox_inches='tight')
    plt.close()
    
    # 4. 不同BI-RADS评级的恶性概率分布
    plt.figure(figsize=(14, 8))
    sns.boxplot(x='actual_birads', y='probability_of_malignancy', data=df_complete, 
                order=sorted(df_complete['actual_birads'].unique(), key=lambda x: birads_severity.get(x, 0)),
                palette=colors[:len(df_complete['actual_birads'].unique())])
    plt.xlabel('Actual BI-RADS Classification')
    plt.ylabel('Predicted Probability of Malignancy')
    plt.title('Distribution of Malignancy Probabilities by BI-RADS Classification', fontweight='bold')
    plt.grid(axis='y', alpha=0.3)
    sns.despine(left=False, bottom=False)
    plt.tight_layout()
    plt.savefig(f'{output_dir}/malignancy_prob_by_birads.png', dpi=300, bbox_inches='tight')
    plt.savefig(f'{output_dir}/malignancy_prob_by_birads.svg', format='svg', bbox_inches='tight')
    plt.close()
    
    # 5. 恶性概率阈值敏感性分析
    thresholds_to_test = np.arange(0.1, 1.0, 0.1)
    sensitivity_list = []
    specificity_list = []
    accuracy_list = []
    f1_list = []
    
    for threshold in thresholds_to_test:
        predictions = (df_complete['probability_of_malignancy'] >= threshold).astype(int)
        tn, fp, fn, tp = confusion_matrix(df_complete['Label'], predictions).ravel()
        
        sensitivity = tp / (tp + fn) if (tp + fn) > 0 else 0
        specificity = tn / (tn + fp) if (tn + fp) > 0 else 0
        accuracy = (tp + tn) / (tp + tn + fp + fn)
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        f1 = 2 * (precision * sensitivity) / (precision + sensitivity) if (precision + sensitivity) > 0 else 0
        
        sensitivity_list.append(sensitivity)
        specificity_list.append(specificity)
        accuracy_list.append(accuracy)
        f1_list.append(f1)
    
    # 绘制不同阈值下的性能指标曲线图
    plt.figure(figsize=(12, 8))
    plt.plot(thresholds_to_test, sensitivity_list, 'o-', label='Sensitivity', color=colors[0])
    plt.plot(thresholds_to_test, specificity_list, 's-', label='Specificity', color=colors[1])
    plt.plot(thresholds_to_test, accuracy_list, '^-', label='Accuracy', color=colors[2])
    plt.plot(thresholds_to_test, f1_list, 'D-', label='F1 Score', color=colors[3])
    
    plt.xlabel('Malignancy Probability Threshold')
    plt.ylabel('Performance Metric Value')
    plt.title('Model Performance Metrics at Different Malignancy Probability Thresholds', fontweight='bold')
    plt.grid(True, alpha=0.3)
    plt.legend(loc='best')
    sns.despine(left=False, bottom=False)
    plt.tight_layout()
    plt.savefig(f'{output_dir}/threshold_performance_metrics.png', dpi=300, bbox_inches='tight')
    plt.savefig(f'{output_dir}/threshold_performance_metrics.svg', format='svg', bbox_inches='tight')
    plt.close()
    
    # 6. 对年龄组分层分析
    # 创建年龄组分类
    df_complete['age_group'] = pd.cut(df_complete['age'], 
                                      bins=[0, 30, 40, 50, 60, 100],
                                      labels=['<30', '30-40', '40-50', '50-60', '>60'])
    
    # 计算各年龄组的AUC
    age_group_aucs = {}
    for age_group in df_complete['age_group'].unique():
        subset = df_complete[df_complete['age_group'] == age_group]
        if len(subset) > 10 and len(subset['Label'].unique()) > 1:  # 确保有足够样本和两个类别
            fpr, tpr, _ = roc_curve(subset['Label'], subset['probability_of_malignancy'])
            age_group_aucs[age_group] = auc(fpr, tpr)
    
    if len(age_group_aucs) > 0:
        plt.figure(figsize=(10, 8))
        bars = plt.bar(age_group_aucs.keys(), age_group_aucs.values(), color=colors)
        
        # 在柱状图上标注AUC值
        for bar in bars:
            height = bar.get_height()
            plt.text(bar.get_x() + bar.get_width()/2., height + 0.02,
                     f'{height:.3f}', ha='center', va='bottom', fontsize=10)
        
        plt.ylim(0, 1.1)
        plt.xlabel('Age Group')
        plt.ylabel('AUC Value')
        plt.title('AUC by Age Group', fontweight='bold')
        plt.grid(axis='y', alpha=0.3)
        sns.despine(left=False, bottom=False)
        plt.tight_layout()
        plt.savefig(f'{output_dir}/auc_by_age_group.png', dpi=300, bbox_inches='tight')
        plt.savefig(f'{output_dir}/auc_by_age_group.svg', format='svg', bbox_inches='tight')
        plt.close()
    
    # 生成综合分析报告
    report = {
        "overall_performance": {
            "auc": roc_auc,
            "auc_95ci_lower": auc_ci[0],
            "auc_95ci_upper": auc_ci[1],
            "overall_birads_accuracy": overall_accuracy
        },
        "birads_accuracies": birads_accuracy,
        "optimal_threshold": {
            "value": thresholds_to_test[np.argmax(f1_list)],
            "sensitivity": sensitivity_list[np.argmax(f1_list)],
            "specificity": specificity_list[np.argmax(f1_list)],
            "accuracy": accuracy_list[np.argmax(f1_list)],
            "f1_score": np.max(f1_list)
        }
    }
    
    # 保存分析报告为JSON
    with open(f'{output_dir}/analysis_report.json', 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=4)
    
    return report

# 主函数 带统计分析
# def main():
#     # 文件路径
#     input_file = "./data/Breast_Linan(2)(1).xlsx"
#     output_file = "./output/breast_ultrasound_results_DSV3.xlsx"
#     output_dir = "./output/output_figures_DSV3/"
    
#     # 确保输出目录存在
#     os.makedirs(os.path.dirname(output_file), exist_ok=True)
#     os.makedirs(output_dir, exist_ok=True)
    
#     # API设置
#     api_type = "deepseek"  # 可以是 "claude"、"deepseek" 或 "openai"
    
#     # API密钥（从环境变量读取）
#     # claude_api_key = os.getenv("ANTHROPIC_API_KEY")
#     # deepseek_api_key = os.getenv("DEEPSEEK_API_KEY")
#     # openai_api_key = os.getenv("OPENAI_API_KEY")
    
#     # 1. 读取数据
#     df = load_data(input_file)
#     if df is None:
#         return
    
#     # 2. 根据选择的API类型进行LLM预测
#     print(f"开始使用 {api_type} API进行LLM预测...")
    
#     try:
#         if api_type.lower() == "claude":
#             df = process_data_with_llm(df, claude_api_key, save_path=output_file, api_type="claude")
#         elif api_type.lower() == "deepseek":
#             df = process_data_with_llm(df, None, save_path=output_file, 
#                                   api_type="deepseek", 
#                                   deepseek_api_key=deepseek_api_key,
#                                   deepseek_model="deepseek-ai/DeepSeek-V3")
#         elif api_type.lower() == "openai":
#             df = process_data_with_llm(df, None, save_path=output_file,
#                                   api_type="openai",
#                                   openai_api_key=openai_api_key,
#                                   openai_model="gpt-4o")
#         else:
#             print(f"不支持的API类型: {api_type}")
#             return
#     except Exception as e:
#         print(f"处理数据时出错: {e}")
#         import traceback
#         traceback.print_exc()
#         return
    
#     # 3. 统计分析
#     print("开始进行统计分析...")
#     try:
#         report = analyze_performance(df, output_dir=output_dir)
        
#         # 4. 输出结果
#         print("\n分析完成! 详细报告已保存至", output_dir)
#         print(f"使用的模型: {api_type}")
#         print(f"总体AUC: {report['overall_performance']['auc']:.3f} (95% CI: {report['overall_performance']['auc_95ci_lower']:.3f}-{report['overall_performance']['auc_95ci_upper']:.3f})")
#         print(f"总体BI-RADS分类准确率: {report['overall_performance']['overall_birads_accuracy']:.2%}")
#         print(f"最佳恶性概率阈值: {report['optimal_threshold']['value']:.2f} (F1分数: {report['optimal_threshold']['f1_score']:.3f})")
#     except Exception as e:
#         print(f"分析数据时出错: {e}")
#         import traceback
#         traceback.print_exc()

def main():
    # 文件路径
    input_file = "./data/Breast_Linan.xlsx"  # 修改为您的乳腺数据文件
    existing_results_file = "./output/Breast/Breast_Linan_results_DSV3.xlsx"  # 已有的结果文件
    output_file = "./output/Breast/Breast_Linan_results_Claude.xlsx"  # 新的输出文件名
    checkpoint_file = "./output/Breast/Breast_Linan_Claude_checkpoint.xlsx"  # 断点恢复文件
    
    # 确保输出目录存在
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    
    # API设置
    api_type = "claude"  # 可以是 "claude"、"deepseek" 或 "openai"
    
    # API密钥（从环境变量读取）
    claude_api_key = os.getenv("ANTHROPIC_API_KEY")
    deepseek_api_key = os.getenv("DEEPSEEK_API_KEY")
    openai_api_key = os.getenv("OPENAI_API_KEY")
    
    # 1. 读取数据
    df = load_data(input_file)
    if df is None:
        return
    
    # 2. 根据选择的API类型进行LLM详细分析
    print(f"开始使用 {api_type} API进行乳腺超声报告的详细分析...")
    
    try:
        if api_type.lower() == "claude":
            results_df = process_data_with_detailed_analysis(
                df, claude_api_key, save_path=output_file, api_type="claude",
                checkpoint_path=checkpoint_file,
                existing_results_file=existing_results_file
            )
        elif api_type.lower() == "deepseek":
            results_df = process_data_with_detailed_analysis(
                df, None, save_path=output_file, 
                api_type="deepseek", 
                deepseek_api_key=deepseek_api_key,
                deepseek_model="deepseek-ai/DeepSeek-V3",
                checkpoint_path=checkpoint_file,
                existing_results_file=existing_results_file
            )
        elif api_type.lower() == "openai":
            results_df = process_data_with_detailed_analysis(
                df, None, save_path=output_file,
                api_type="openai",
                openai_api_key=openai_api_key,
                openai_model="gpt-4o",
                checkpoint_path=checkpoint_file,
                existing_results_file=existing_results_file
            )
        else:
            print(f"不支持的API类型: {api_type}")
            return
                
        # 结果统计代码...
        if results_df is not None:
            # 统计分析信息
            patient_count = len(results_df['patient_number'].unique())
            
            # 分别统计结节和腺体
            nodule_count = len(results_df[results_df['type'] == 'nodule'])
            gland_count = len(results_df[results_df['type'] == 'gland'])
            
            # 输出结果摘要
            print(f"\n分析完成! 结果已保存至: {output_file}")
            print(f"\n处理了 {patient_count} 位患者")
            print(f"共识别出 {nodule_count} 个结节和 {gland_count} 个腺体")
            
            # 计算平均恶性概率
            mean_malignancy = results_df['overall_malignancy_probability'].mean()
            print(f"患者整体恶性概率平均值: {mean_malignancy:.2%}")
    
    except Exception as e:
        print(f"处理数据时出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()