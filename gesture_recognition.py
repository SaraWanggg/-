import cv2
import mediapipe as mp
import numpy as np

class GestureRecognizer:
    def __init__(self):
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,  # 只检测一只手
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.mp_drawing = mp.solutions.drawing_utils

    def vector_2d_angle(self, v1, v2):
        """计算两个向量之间的角度"""
        v1 = np.array(v1)
        v2 = np.array(v2)
        v1_norm = np.linalg.norm(v1)
        v2_norm = np.linalg.norm(v2)
        cos_value = np.dot(v1, v2) / (v1_norm * v2_norm)
        angle = np.arccos(cos_value) * 180 / np.pi
        return angle

    def hand_angle(self, landmarks):
        """计算各个手指的弯曲角度"""
        angle_list = []
        # 将landmarks转换为numpy数组
        landmarks = np.array(landmarks)
        
        # thumb 大拇指
        angle_ = self.vector_2d_angle(landmarks[3] - landmarks[4], landmarks[0] - landmarks[2])
        angle_list.append(angle_)
        # index 食指
        angle_ = self.vector_2d_angle(landmarks[0] - landmarks[6], landmarks[7] - landmarks[8])
        angle_list.append(angle_)
        # middle 中指
        angle_ = self.vector_2d_angle(landmarks[0] - landmarks[10], landmarks[11] - landmarks[12])
        angle_list.append(angle_)
        # ring 无名指
        angle_ = self.vector_2d_angle(landmarks[0] - landmarks[14], landmarks[15] - landmarks[16])
        angle_list.append(angle_)
        # pink 小拇指
        angle_ = self.vector_2d_angle(landmarks[0] - landmarks[18], landmarks[19] - landmarks[20])
        angle_list.append(angle_)
        angle_list = [abs(a) for a in angle_list]
        return angle_list

    def h_gesture(self, angle_list):
        """通过二维特征确定手指所摆出的手势"""
        thr_angle = 65.
        thr_angle_thumb = 53.
        thr_angle_s = 49.
        gesture_str = "none"
        if (angle_list[0] > thr_angle_thumb) and (angle_list[1] > thr_angle) and (angle_list[2] > thr_angle) and (
                angle_list[3] > thr_angle) and (angle_list[4] > thr_angle):
            gesture_str = "拳头"
        elif (angle_list[0] < thr_angle_s) and (angle_list[1] < thr_angle_s) and (angle_list[2] > thr_angle) and (
                angle_list[3] > thr_angle) and (angle_list[4] > thr_angle):
            gesture_str = "爱心"
        elif (angle_list[0] < thr_angle_s) and (angle_list[1] < thr_angle_s) and (angle_list[2] > thr_angle) and (
                angle_list[3] > thr_angle) and (angle_list[4] < thr_angle_s):
            gesture_str = "剪刀"
        elif (angle_list[0] < thr_angle_s) and (angle_list[1] > thr_angle) and (angle_list[2] > thr_angle) and (
                angle_list[3] > thr_angle) and (angle_list[4] > thr_angle):
            gesture_str = "点赞"
        elif (angle_list[0] > 5) and (angle_list[1] < thr_angle_s) and (angle_list[2] > thr_angle) and (
                angle_list[3] > thr_angle) and (angle_list[4] > thr_angle):
            gesture_str = "数字1"
        elif (angle_list[0] > thr_angle_thumb) and (angle_list[1] < thr_angle_s) and (angle_list[2] < thr_angle_s) and (
                angle_list[3] > thr_angle) and (angle_list[4] > thr_angle):
            gesture_str = "数字2"
        elif (angle_list[0] > thr_angle_thumb) and (angle_list[1] < thr_angle_s) and (angle_list[2] < thr_angle_s) and (
                angle_list[3] < thr_angle_s) and (angle_list[4] > thr_angle):
            gesture_str = "数字3"
        elif (angle_list[0] > thr_angle_thumb) and (angle_list[1] > thr_angle) and (angle_list[2] < thr_angle_s) and (
                angle_list[3] < thr_angle_s) and (angle_list[4] < thr_angle_s):
            gesture_str = "OK"
        elif (angle_list[0] > thr_angle_thumb) and (angle_list[1] < thr_angle_s) and (angle_list[2] < thr_angle_s) and (
                angle_list[3] < thr_angle_s) and (angle_list[4] < thr_angle_s):
            gesture_str = "数字4"
        elif (angle_list[0] < thr_angle_s) and (angle_list[1] < thr_angle_s) and (angle_list[2] < thr_angle_s) and (
                angle_list[3] < thr_angle_s) and (angle_list[4] < thr_angle_s):
            gesture_str = "数字5"
        return gesture_str

    def process_frame(self, frame):
        """处理手势识别"""
        try:
            # 转换颜色空间
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.hands.process(frame_rgb)
            
            if results.multi_hand_landmarks:
                for hand_landmarks in results.multi_hand_landmarks:
                    # 绘制手部关键点
                    self.mp_drawing.draw_landmarks(
                        frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)
                    
                    # 获取手势类型
                    landmarks = np.array([(lm.x, lm.y) for lm in hand_landmarks.landmark])
                    angle_list = self.hand_angle(landmarks)
                    gesture = self.h_gesture(angle_list)
                    
                    # 添加调试信息
                    if gesture != "none":
                        print(f"识别到手势: {gesture}")
                    
                    return frame, gesture
            
            return frame, None
        except Exception as e:
            print(f"手势识别错误: {str(e)}")
            return frame, None 