import cv2
import mediapipe as mp
import numpy as np

class EmotionRecognizer:
    def __init__(self):
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,  # 只检测一个人脸
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
            refine_landmarks=False  # 不细化特征点
        )
        self.mp_drawing = mp.solutions.drawing_utils

    def get_emotion_from_landmarks(self, landmarks):
        """根据面部特征点分析表情"""
        # 获取关键特征点
        left_eye = landmarks[33]  # 左眼外角
        right_eye = landmarks[263]  # 右眼外角
        mouth_left = landmarks[61]  # 嘴角
        mouth_right = landmarks[291]
        mouth_top = landmarks[13]  # 上唇
        mouth_bottom = landmarks[14]  # 下唇
        
        # 计算眼睛开合程度
        eye_distance = np.linalg.norm(np.array([left_eye.x - right_eye.x, left_eye.y - right_eye.y]))
        
        # 计算嘴角上扬程度
        mouth_width = np.linalg.norm(np.array([mouth_right.x - mouth_left.x, mouth_right.y - mouth_left.y]))
        mouth_height = np.linalg.norm(np.array([mouth_bottom.x - mouth_top.x, mouth_bottom.y - mouth_top.y]))
        
        # 简单的表情判断逻辑
        if mouth_height > 0.1:  # 嘴巴张开较大
            return "惊讶"
        elif mouth_width > 0.3 and mouth_height < 0.05:  # 嘴角上扬
            return "开心"
        elif eye_distance < 0.1:  # 眼睛眯起
            return "生气"
        else:
            return "平静"

    def process_frame(self, frame, scale_percent=50):
        """处理情感分析"""
        try:
            # 降低图像分辨率
            width = int(frame.shape[1] * scale_percent / 100)
            height = int(frame.shape[0] * scale_percent / 100)
            frame = cv2.resize(frame, (width, height))
            
            # 转换颜色空间
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.face_mesh.process(frame_rgb)
            
            if results.multi_face_landmarks:
                for face_landmarks in results.multi_face_landmarks:
                    # 绘制面部特征点
                    self.mp_drawing.draw_landmarks(
                        frame, face_landmarks, self.mp_face_mesh.FACEMESH_TESSELATION)
                    
                    # 获取表情
                    emotion = self.get_emotion_from_landmarks(face_landmarks.landmark)
                    return frame, emotion
            
            return frame, None
        except Exception as e:
            print(f"情感分析错误: {str(e)}")
            return frame, None 