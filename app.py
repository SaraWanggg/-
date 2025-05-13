from flask import Flask, render_template
from flask_socketio import SocketIO, emit
import cv2
import numpy as np
import pyttsx3
import base64
import io
from PIL import Image
import threading
from concurrent.futures import ThreadPoolExecutor
import time
from gesture_recognition import GestureRecognizer
from emotion_recognition import EmotionRecognizer
from speech_module import SpeechModule

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
socketio = SocketIO(app)

# 百度语音API信息
API_KEY = 'i6jD0ddvKDuFs8xEpGILYHAR'
SECRET_KEY = 'XdcB5AEb2EqjJpZf2N92Olkvr9FCCuCO'

# DeepSeek API信息
DEEPSEEK_API_KEY = "sk-a6a93b36ac7a42bf9177f759d3f7da3e"

# 初始化语音引擎
engine = pyttsx3.init()

# 初始化识别器
gesture_recognizer = None
emotion_recognizer = None
speech_module = None

# 性能优化参数
EMOTION_PROCESS_INTERVAL = 10  # 每10秒处理一次情感
GESTURE_PROCESS_INTERVAL = 5   # 每5帧处理一次手势
SCALE_PERCENT = 50  # 降低到原来的50%

# 创建线程池
executor = ThreadPoolExecutor(max_workers=2)  # 使用2个线程处理

# 全局变量用于存储上次处理时间和功能状态
last_emotion_process_time = 0
last_gesture_process_time = 0
feature_status = {
    'gesture': False,
    'emotion': False,
    'voice': False
}

def initialize_feature(feature):
    """初始化特定功能"""
    global gesture_recognizer, emotion_recognizer, speech_module
    
    try:
        if feature == 'gesture' and gesture_recognizer is None:
            print(f"正在初始化手势识别功能...")
            gesture_recognizer = GestureRecognizer()
            print(f"手势识别功能初始化完成")
        elif feature == 'emotion' and emotion_recognizer is None:
            print(f"正在初始化情感分析功能...")
            emotion_recognizer = EmotionRecognizer()
            print(f"情感分析功能初始化完成")
        elif feature == 'voice' and speech_module is None:
            print(f"正在初始化语音识别功能...")
            speech_module = SpeechModule()
            print(f"语音识别功能初始化完成")
        return True
    except Exception as e:
        print(f"初始化{feature}功能时出错: {str(e)}")
        return False

def cleanup_feature(feature):
    """清理特定功能的资源"""
    global gesture_recognizer, emotion_recognizer, speech_module
    
    try:
        if feature == 'gesture':
            gesture_recognizer = None
        elif feature == 'emotion':
            emotion_recognizer = None
        elif feature == 'voice':
            speech_module = None
        print(f"已清理{feature}功能资源")
        return True
    except Exception as e:
        print(f"清理{feature}功能资源时出错: {str(e)}")
        return False

def get_token():
    """获取百度语音API的token"""
    url = f"https://openapi.baidu.com/oauth/2.0/token?grant_type=client_credentials&client_id={API_KEY}&client_secret={SECRET_KEY}"
    res = requests.get(url)
    return res.json()['access_token']

def speech_recognition(audio_data):
    """语音识别"""
    try:
        token = get_token()
        speech_base64 = base64.b64encode(audio_data).decode('utf-8')
        length = len(audio_data)
        
        headers = {'Content-Type': 'application/json'}
        data = {
            'format': 'wav',
            'rate': 16000,
            'channel': 1,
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

def get_ai_response(text):
    """获取AI回复"""
    try:
        system_prompt = """你是一个医院助理的医疗机器人，名叫小飞。你需要：
1. 给患者提供关爱和关怀
2. 用温暖友善的语气交流
3. 作为机械臂助手，可以帮患者拿东西
4. 在回答中体现专业性和同理心
5. 适当询问患者的感受和需求
请用简短、温暖的方式回答。"""
        
        url = "https://api.deepseek.com/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "deepseek-chat",
            "messages": [
                {"role": "system", "content": system_prompt},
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

def text_to_speech(text):
    """文字转语音"""
    try:
        token = get_token()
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
            audio_data = response.content
            return audio_data
        else:
            print(f"语音合成失败: {response.text}")
            return None
    except Exception as e:
        print(f"语音合成错误: {str(e)}")
        return None

def process_frame_async(frame_data, process_gesture, process_emotion):
    """异步处理帧"""
    global last_emotion_process_time, last_gesture_process_time
    
    try:
        # 添加调试信息
        print(f"开始处理帧 - 手势: {process_gesture}, 情感: {process_emotion}")
        print(f"当前功能状态 - 手势识别器: {gesture_recognizer is not None}, 情感分析器: {emotion_recognizer is not None}")
        
        # 解码base64图像数据
        frame_data = frame_data.split(',')[1]
        frame_bytes = base64.b64decode(frame_data)
        frame_array = np.frombuffer(frame_bytes, dtype=np.uint8)
        frame = cv2.imdecode(frame_array, cv2.IMREAD_COLOR)
        
        if frame is None:
            print("错误：无法解码图像数据")
            return
            
        print(f"图像尺寸: {frame.shape}")
        
        current_time = time.time()
        processed_frame = frame
        
        # 处理手势识别
        if process_gesture and gesture_recognizer:
            time_since_last = current_time - last_gesture_process_time
            print(f"距离上次手势处理: {time_since_last:.2f}秒")
            
            if time_since_last >= GESTURE_PROCESS_INTERVAL / 30:
                print("开始手势识别处理")
                processed_frame, gesture = gesture_recognizer.process_frame(frame)
                if gesture:
                    print(f"检测到手势: {gesture}")
                    socketio.emit('gesture_detected', {'gesture': gesture})
                else:
                    print("未检测到手势")
                last_gesture_process_time = current_time
            else:
                print(f"跳过手势处理，等待间隔: {GESTURE_PROCESS_INTERVAL / 30 - time_since_last:.2f}秒")
        
        # 处理情感分析
        if process_emotion and emotion_recognizer:
            time_since_last = current_time - last_emotion_process_time
            print(f"距离上次情感处理: {time_since_last:.2f}秒")
            
            if time_since_last >= EMOTION_PROCESS_INTERVAL:
                print("开始情感分析处理")
                processed_frame, emotion = emotion_recognizer.process_frame(processed_frame, SCALE_PERCENT)
                if emotion:
                    print(f"检测到情感: {emotion}")
                    socketio.emit('emotion_analyzed', {'emotion': emotion})
                else:
                    print("未检测到情感")
                last_emotion_process_time = current_time
            else:
                print(f"跳过情感处理，等待间隔: {EMOTION_PROCESS_INTERVAL - time_since_last:.2f}秒")
        
        # 将处理后的帧转换回base64
        _, buffer = cv2.imencode('.jpg', processed_frame)
        processed_frame_base64 = base64.b64encode(buffer).decode('utf-8')
        
        # 发送处理后的帧
        socketio.emit('frame_processed', {'frame': f'data:image/jpeg;base64,{processed_frame_base64}'})
        print("已发送处理后的帧")
        
    except Exception as e:
        print(f"处理帧时出错: {str(e)}")
        import traceback
        print(traceback.format_exc())
        socketio.emit('error', {'message': str(e)})

@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('connect')
def handle_connect():
    print('Client connected')
    # 发送连接成功消息
    emit('connection_status', {'status': 'connected'})

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')
    # 清理所有资源
    for feature in feature_status:
        if feature_status[feature]:
            cleanup_feature(feature)
            feature_status[feature] = False

@socketio.on('update_feature_status')
def handle_feature_status(data):
    """处理功能状态更新"""
    feature = data['feature']
    status = data['status']
    
    print(f"更新功能状态 - {feature}: {status}")
    
    try:
        if status:
            # 初始化功能
            if initialize_feature(feature):
                feature_status[feature] = True
                print(f"{feature}功能已开启")
                # 发送状态更新确认
                emit('feature_status_updated', {
                    'feature': feature,
                    'status': True,
                    'success': True
                })
            else:
                print(f"{feature}功能初始化失败")
                emit('feature_status_updated', {
                    'feature': feature,
                    'status': False,
                    'success': False,
                    'error': '功能初始化失败'
                })
        else:
            # 清理功能资源
            if cleanup_feature(feature):
                feature_status[feature] = False
                print(f"{feature}功能已关闭")
                # 发送状态更新确认
                emit('feature_status_updated', {
                    'feature': feature,
                    'status': False,
                    'success': True
                })
            else:
                print(f"{feature}功能清理失败")
                emit('feature_status_updated', {
                    'feature': feature,
                    'status': True,
                    'success': False,
                    'error': '功能清理失败'
                })
    except Exception as e:
        print(f"更新功能状态失败: {str(e)}")
        emit('feature_status_updated', {
            'feature': feature,
            'status': False,
            'success': False,
            'error': str(e)
        })

@socketio.on('process_frame')
def handle_frame(data):
    # 添加调试信息
    print(f"收到帧处理请求 - 手势: {data.get('processGesture', False)}, 情感: {data.get('processEmotion', False)}")
    print(f"当前功能状态 - 手势识别器: {gesture_recognizer is not None}, 情感分析器: {emotion_recognizer is not None}")
    
    # 检查功能状态
    if data.get('processGesture', False) and not gesture_recognizer:
        print("手势识别功能未初始化")
        socketio.emit('error', {'message': '手势识别功能未初始化'})
        return
    if data.get('processEmotion', False) and not emotion_recognizer:
        print("情感分析功能未初始化")
        socketio.emit('error', {'message': '情感分析功能未初始化'})
        return
    
    # 使用线程池异步处理帧
    executor.submit(process_frame_async, 
                   data['frame'], 
                   data.get('processGesture', False),
                   data.get('processEmotion', False))

@socketio.on('process_audio')
def handle_audio(data):
    """处理语音数据"""
    if not speech_module:
        socketio.emit('error', {'message': '语音识别功能未初始化'})
        return
        
    try:
        # 解码音频数据
        audio_data = base64.b64decode(data['audio'].split(',')[1])
        
        # 使用语音模块处理音频
        text, reply, audio = speech_module.process_audio(audio_data)
        
        if text:
            # 发送识别结果
            socketio.emit('speech_recognized', {'text': text})
            
            if reply:
                # 发送AI回复
                socketio.emit('ai_response', {'text': reply})
                
                if audio:
                    # 发送语音数据
                    socketio.emit('voice_response', {
                        'audio': f'data:audio/mp3;base64,{base64.b64encode(audio).decode("utf-8")}'
                    })
    except Exception as e:
        print(f"处理语音时出错: {str(e)}")
        socketio.emit('error', {'message': str(e)})

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5000) 