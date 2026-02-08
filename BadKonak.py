import cv2
import time
import threading
from collections import deque
import mediapipe as mp
from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController

# --- تنظیمات سیستم کنترل ---
CAM_INDEX = 0
FRAME_W, FRAME_H = 640, 480
# سرعت 20 درصد کمتر نسبت به 1.8 اولیه
SENS_X, SENS_Y = 1.44, 1.44 
DEADZONE_PX = 1.5
POS_EMA_ALPHA = 0.4
DELTA_EMA_ALPHA = 0.6
MA_WINDOW = 4
MAX_REL = 30

shared_move = [0, 0]
shared_flags = {'shoot': False, 'aim': False}

def vision_thread():
    global SENS_X, SENS_Y
    
    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(max_num_hands=1, model_complexity=0, 
                           min_detection_confidence=0.6, min_tracking_confidence=0.6)
    
    cap = cv2.VideoCapture(CAM_INDEX)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_H)

    pos_hist_x, pos_hist_y = deque(maxlen=MA_WINDOW), deque(maxlen=MA_WINDOW)
    prev_pos_avg_x = prev_pos_avg_y = None
    pos_ema_x = pos_ema_y = delta_ema_x = delta_ema_y = None
    frac_accum_x = frac_accum_y = 0.0

    while cap.isOpened():
        success, frame = cap.read()
        if not success: break

        frame = cv2.flip(frame, 1)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = hands.process(rgb)

        if res.multi_hand_landmarks:
            hand_lms = res.multi_hand_landmarks[0]
            lm = hand_lms.landmark
            
            # تشخیص ژست‌ها
            idx_open = lm[8].y < lm[6].y
            mid_open = lm[12].y < lm[10].y
            ring_open = lm[16].y < lm[14].y
            pink_open = lm[20].y < lm[18].y
            four_closed = not (idx_open or mid_open or ring_open or pink_open)
            
            shared_flags['aim'] = four_closed
            shared_flags['shoot'] = (not idx_open) and (not four_closed)

            # لندمارک 5 برای حرکت
            x_pix, y_pix = lm[5].x * FRAME_W, lm[5].y * FRAME_H
            pos_ema_x = (POS_EMA_ALPHA * x_pix + (1 - POS_EMA_ALPHA) * (pos_ema_x or x_pix))
            pos_ema_y = (POS_EMA_ALPHA * y_pix + (1 - POS_EMA_ALPHA) * (pos_ema_y or y_pix))
            
            pos_hist_x.append(pos_ema_x); pos_hist_y.append(pos_ema_y)
            pos_avg_x = sum(pos_hist_x) / len(pos_hist_x)
            pos_avg_y = sum(pos_hist_y) / len(pos_hist_y)

            dx = pos_avg_x - (prev_pos_avg_x or pos_avg_x)
            dy = pos_avg_y - (prev_pos_avg_y or pos_avg_y)
            prev_pos_avg_x, prev_pos_avg_y = pos_avg_x, pos_avg_y

            if abs(dx) < DEADZONE_PX: dx = 0
            if abs(dy) < DEADZONE_PX: dy = 0

            delta_ema_x = (DELTA_EMA_ALPHA * dx + (1 - DELTA_EMA_ALPHA) * (delta_ema_x or 0))
            delta_ema_y = (DELTA_EMA_ALPHA * dy + (1 - DELTA_EMA_ALPHA) * (delta_ema_y or 0))

            # --- اصلاح نهایی جهت محور Y ---
            # در OpenCV مقدار y با پایین آمدن دست زیاد می‌شود. 
            # در Ursina برای بالا نگاه کردن باید از rotation_x کم کنیم.
            mxf = delta_ema_x * SENS_X
            myf = delta_ema_y * SENS_Y # اینجا مقدار مثبت باقی می‌ماند تا در Ursina کسر شود

            frac_accum_x += mxf
            frac_accum_y += myf
            
            shared_move[0] = int(max(-MAX_REL, min(MAX_REL, frac_accum_x)))
            shared_move[1] = int(max(-MAX_REL, min(MAX_REL, frac_accum_y)))
            frac_accum_x -= shared_move[0]
            frac_accum_y -= shared_move[1]

        # نمایش دیباگ در پنجره OpenCV
        cv2.putText(frame, f"Sens: {SENS_X:.2f}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        cv2.imshow("Vision Core", frame)
        
        key = cv2.waitKey(1) & 0xFF
        if key == 27: break
        # امکان تغییر حساسیت از داخل پنجره OpenCV
        if key in (ord('+'), ord('=')): SENS_X *= 1.1; SENS_Y *= 1.1
        if key in (ord('-'), ord('_')): SENS_X *= 0.9; SENS_Y *= 0.9

    cap.release()
    cv2.destroyAllWindows()

# اجرای Thread بینایی
t = threading.Thread(target=vision_thread, daemon=True)
t.start()

# --- تنظیمات بازی Ursina ---
app = Ursina()
window.exit_button.visible = False

Sky()
ground = Entity(model='plane', scale=(200,1,200), color=color.light_gray, collider='box')
score = 0
score_text = Text(text=f"Score: {score}", position=(-0.85, 0.45), scale=2)

player = FirstPersonController(speed=8, gravity=0)
player.cursor.visible = False

# مدل دست/سوزن
hand = Entity(model='cube', scale=(0.1, 0.1, 1), color=color.azure, 
              parent=camera, position=(0.5, -0.4, 1), collider='box')

balloons = []

def create_balloon():
    dist = random.uniform(10, 22)
    angle = random.uniform(0, 360)
    x = math.cos(math.radians(angle)) * dist
    z = math.sin(math.radians(angle)) * dist
    b = Entity(model='sphere', color=color.random_color(), scale=1.5,
               position=(x, random.uniform(5, 12), z), collider='sphere')
    s = Entity(model='cube', scale=(0.05, b.y, 0.05), position=(x, b.y/2, z), color=color.black)
    balloons.append({'b': b, 's': s})

for _ in range(15): create_balloon()

last_shoot_state = False

def update():
    global score, last_shoot_state, SENS_X, SENS_Y
    
    # اعمال چرخش دوربین
    # حرکت افقی (دوران حول محور Y)
    player.rotation_y += shared_move[0] * 0.5
    
    # حرکت عمودی (دوران حول محور X)
    # اینجا علامت منفی (-) تضمین می‌کند که با بالا رفتن دست، دوربین بالا برود
    camera.rotation_x -= shared_move[1] * 0.5 
    camera.rotation_x = clamp(camera.rotation_x, -80, 80)
    
    # ریست کردن مقادیر برای فریم بعد
    shared_move[0] = 0
    shared_move[1] = 0

    # ژست Aim (زوم)
    if shared_flags['aim']:
        camera.fov = lerp(camera.fov, 35, time.dt * 10)
    else:
        camera.fov = lerp(camera.fov, 90, time.dt * 10)

    # ژست شلیک
    current_shoot = shared_flags['shoot']
    if current_shoot and not last_shoot_state:
        hand.animate_position((0.5, -0.4, 1.8), duration=0.06, curve=curve.out_expo)
        hit_info = raycast(camera.world_position, camera.forward, distance=25)
        if hit_info.hit:
            for item in balloons[:]:
                if item['b'] == hit_info.entity:
                    score += 1
                    score_text.text = f"Score: {score}"
                    # افکت کوچک هنگام ترکیدن
                    item['b'].animate_scale(0, duration=0.1)
                    destroy(item['b'], delay=0.1)
                    destroy(item['s'], delay=0.1)
                    balloons.remove(item)
                    create_balloon()
    elif not current_shoot and last_shoot_state:
        hand.animate_position((0.5, -0.4, 1), duration=0.1)
    
    last_shoot_state = current_shoot

    # حرکت بادکنک‌ها
    for item in balloons:
        item['b'].y -= 0.6 * time.dt
        item['s'].scale_y = item['b'].y
        item['s'].y = item['b'].y / 2
        if item['b'].y < 0: item['b'].y = 18

# مدیریت کلیدهای کیبورد در خود بازی
def input(key):
    global SENS_X, SENS_Y
    if key == 'escape': quit()
    if key == 'r': # ریست کردن امتیاز
        global score
        score = 0
        score_text.text = "Score: 0"

app.run()