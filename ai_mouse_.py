import cv2
import time
import mediapipe as mp
import numpy as np
import ctypes
import keyboard

# 1. 설정값 및 초기화
CusorSmooth = int(input("마우스 감속도를 입력하세요 5~10"))
if CusorSmooth > 10:
    CusorSmooth = 10
elif CusorSmooth < 5:
    CusorSmooth = 5
SMOOTHENING = CusorSmooth
DOUBLE_CLICK_INTERVAL = 0.5

user32 = ctypes.windll.user32
WHEEL = 0x0800
LEFT_DOWN, LEFT_UP = 0x0002, 0x0004
RIGHT_DOWN, RIGHT_UP = 0x0008, 0x0010

def move_mouse_absolute(x, y, screen_w, screen_h):
    nx = int(x * 65535 / screen_w)
    ny = int(y * 65535 / screen_h)
    user32.mouse_event(0x0001 | 0x8000, nx, ny, 0, 0)

# AI 엔진 및 변수 초기화
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7, min_tracking_confidence=0.7)
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

screen_width = user32.GetSystemMetrics(0)
screen_height = user32.GetSystemMetrics(1)

prev_x, prev_y = 0, 0
is_left_down, is_right_down = False, False
prev_mid_folded = False 
last_click_time = 0

print("[AI Virtual Mouse is working...]")

while cap.isOpened():
    success, image = cap.read()
    if not success: continue

    image = cv2.flip(image, 1)
    results = hands.process(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))

    if results.multi_hand_landmarks:
        for hand_landmarks in results.multi_hand_landmarks:
            lm = hand_landmarks.landmark
            
            # 접힘 규칙
            idx_folded = lm[8].y >= lm[6].y
            mid_folded = lm[12].y >= lm[10].y
            rng_folded = lm[16].y >= lm[14].y
            pinky_folded = lm[20].y >= lm[18].y
            
            # 1. 중지 더블클릭
            if not prev_mid_folded and mid_folded:
                if time.time() - last_click_time > DOUBLE_CLICK_INTERVAL:
                    user32.mouse_event(LEFT_DOWN | LEFT_UP, 0, 0, 0, 0)
                    time.sleep(0.05)
                    user32.mouse_event(LEFT_DOWN | LEFT_UP, 0, 0, 0, 0)
                    last_click_time = time.time()
            prev_mid_folded = mid_folded

            # 2. 검지(좌) / 약지(우) 클릭
            if idx_folded and not is_left_down:
                user32.mouse_event(LEFT_DOWN, 0, 0, 0, 0); is_left_down = True
            elif not idx_folded and is_left_down:
                user32.mouse_event(LEFT_UP, 0, 0, 0, 0); is_left_down = False
            
            if rng_folded and not is_right_down:
                user32.mouse_event(RIGHT_DOWN, 0, 0, 0, 0); is_right_down = True
            elif not rng_folded and is_right_down:
                user32.mouse_event(RIGHT_UP, 0, 0, 0, 0); is_right_down = False

            # 3. 휠 제어 (지연 없이 즉각 반응)
            if pinky_folded:
                user32.mouse_event(WHEEL, 0, 0, 120, 0)
            elif lm[4].x >= lm[0].x:
                user32.mouse_event(WHEEL, 0, 0, -120, 0)

            # 4. 이동
            tx = int(np.interp(lm[0].x, (0.1, 0.9), (0, screen_width)))
            ty = int(np.interp(lm[0].y, (0.1, 0.9), (0, screen_height)))
            curr_x = prev_x + (tx - prev_x) / SMOOTHENING
            curr_y = prev_y + (ty - prev_y) / SMOOTHENING
            move_mouse_absolute(int(curr_x), int(curr_y), screen_width, screen_height)
            prev_x, prev_y = curr_x, curr_y

    if cv2.waitKey(1) & 0xFF == 27: break

cap.release()
cv2.destroyAllWindows()
