import requests
import json
import base64
import wave
import pyaudio
import io
import tempfile
import os

class SpeechModule:
    def __init__(self):
        # 百度语音API信息
        self.API_KEY = 'i6jD0ddvKDuFs8xEpGILYHAR'
        self.SECRET_KEY = 'XdcB5AEb2EqjJpZf2N92Olkvr9FCCuCO'
        
        # DeepSeek API信息
        self.DEEPSEEK_API_KEY = "sk-a6a93b36ac7a42bf9177f759d3f7da3e"
        
        # 录音参数
        self.FORMAT = pyaudio.paInt16
        self.CHANNELS = 1
        self.RATE = 16000
        self.CHUNK = 1024
        
        # 系统提示词
        self.system_prompt = """你是一个医院助理的医疗机器人，名叫小飞。你需要：
1. 给患者提供关爱和关怀
2. 用温暖友善的语气交流
3. 作为机械臂助手，可以帮患者拿东西
4. 在回答中体现专业性和同理心
5. 适当询问患者的感受和需求
请用简短、温暖的方式回答。"""

    def get_token(self):
        """获取百度语音API的token"""
        url = f"https://openapi.baidu.com/oauth/2.0/token?grant_type=client_credentials&client_id={self.API_KEY}&client_secret={self.SECRET_KEY}"
        res = requests.get(url)
        return res.json()['access_token']

    def speech_recognition(self, audio_data):
        """语音识别"""
        try:
            token = self.get_token()
            speech_base64 = base64.b64encode(audio_data).decode('utf-8')
            length = len(audio_data)
            
            headers = {'Content-Type': 'application/json'}
            data = {
                'format': 'wav',
                'rate': self.RATE,
                'channel': self.CHANNELS,
                'token': token,
                'cuid': '123456PYQT',
                'len': length,
                'speech': speech_base64,
                'dev_pid': 1537  # 普通话
            }
            
            url = 'https://vop.baidu.com/server_api'
            response = requests.post(url, headers=headers, data=json.dumps(data))
            result = response.json()
            
            if result.get('err_no') == 0:
                return result['result'][0]
            else:
                print(f"识别失败: {result.get('err_msg', '未知错误')}")
                return None
                
        except Exception as e:
            print(f"识别错误: {str(e)}")
            return None

    def get_ai_response(self, text):
        """获取AI回复"""
        try:
            url = "https://api.deepseek.com/v1/chat/completions"
            headers = {
                "Authorization": f"Bearer {self.DEEPSEEK_API_KEY}",
                "Content-Type": "application/json"
            }
            data = {
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": text}
                ],
                "temperature": 0.7,
                "max_tokens": 512
            }
            
            response = requests.post(url, headers=headers, json=data)
            result = response.json()
            
            if "choices" in result and len(result["choices"]) > 0:
                return result["choices"][0]["message"]["content"]
            else:
                print("DeepSeek API 调用失败")
                return None
                
        except Exception as e:
            print(f"DeepSeek API 错误: {str(e)}")
            return None

    def text_to_speech(self, text):
        """文字转语音"""
        try:
            token = self.get_token()
            url = "http://tsn.baidu.com/text2audio"
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded'
            }
            data = {
                'tex': text,
                'tok': token,
                'cuid': '123456PYQT',
                'ctp': 1,
                'lan': 'zh',
                'vol': 5,
                'per': 0
            }
            response = requests.post(url, headers=headers, data=data)
            if 'audio' in response.headers['Content-Type']:
                return response.content
            else:
                print(f"语音合成失败: {response.text}")
                return None
        except Exception as e:
            print(f"语音合成错误: {str(e)}")
            return None

    def process_audio(self, audio_data):
        """处理音频数据，返回识别文本、AI回复和语音数据"""
        try:
            # 语音识别
            text = self.speech_recognition(audio_data)
            if not text:
                return None, None, None
            
            # 获取AI回复
            reply = self.get_ai_response(text)
            if not reply:
                return text, None, None
            
            # 文字转语音
            audio = self.text_to_speech(reply)
            
            return text, reply, audio
            
        except Exception as e:
            print(f"处理音频时出错: {str(e)}")
            return None, None, None

    def convert_audio_format(self, audio_data, from_format='wav', to_format='wav'):
        """转换音频格式"""
        try:
            # 创建临时文件
            with tempfile.NamedTemporaryFile(suffix=f'.{from_format}', delete=False) as temp_in:
                temp_in.write(audio_data)
                temp_in_path = temp_in.name

            with tempfile.NamedTemporaryFile(suffix=f'.{to_format}', delete=False) as temp_out:
                temp_out_path = temp_out.name

            # 使用ffmpeg转换格式
            os.system(f'ffmpeg -i {temp_in_path} {temp_out_path} -y')

            # 读取转换后的文件
            with open(temp_out_path, 'rb') as f:
                converted_data = f.read()

            # 清理临时文件
            os.unlink(temp_in_path)
            os.unlink(temp_out_path)

            return converted_data
        except Exception as e:
            print(f"音频格式转换错误: {str(e)}")
            return None
