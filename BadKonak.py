import cv2  # پردازش تصویر و ورودی وبکم
import time  # اندازه‌گیری زمان برای FPS و اینرسی
from collections import deque  # صف برای میانگین‌گیری پنجره‌ای
import mediapipe as mp  # تشخیص دست و لندمارک‌ها
import pydirectinput as pdi  # شبیه‌سازی ورودی ماوس سازگار با بازی‌ها
from ursina.prefabs.first_person_controller import FirstPersonController


# تنظیمات عمومی
CAM_INDEX = 0  # شماره‌ی وبکم
FRAME_W, FRAME_H = 640, 480  # رزولوشن ورودی برای سرعت بهتر
SHOW_DEBUG = True  # نمایش متن دیباگ روی فریم

# تنظیمات نرمی حرکت (Smoothing)
POS_EMA_ALPHA = 0.40  # ضریب EMA روی موقعیت (0..1) – هرچه بزرگ‌تر، سریع‌تر و کم‌نرم‌تر
DELTA_EMA_ALPHA = 0.60  # ضریب EMA روی دلتا – کنترل نوسان ریز
MA_WINDOW = 4  # طول پنجره‌ی میانگین‌گیری روی موقعیت (3 تا 6 مناسب است)
DEADZONE_PX = 1.5  # حذف حرکت‌های خیلی ریز (پیکسل فریم)، برای جلوگیری از لرزش

# تنظیمات حساسیت/سرعت و محدودیت
SENS_X = 1.8  # حساسیت افقی – با کلیدها قابل تغییر
SENS_Y = 1.8  # حساسیت عمودی – با کلیدها قابل تغییر
MAX_REL = 30  # سقف حرکت نسبی هر فریم (پیکسل صفحه) – از پرش جلوگیری می‌کند
INVERT_Y = False  # وارونگی محور عمودی – با کلید I تغییر می‌کند

#  pydirectinput
pdi.PAUSE = 0  # بدون تاخیر بین دستورات
pdi.FAILSAFE = False  # غیرفعال کردن failsafe گوشه‌ی صفحه


# مدریت دکمه‌ها (برای جلوگیری از اسپم Down/Up)

lmb_down = False  # وضعیت نگه‌داشتن کلیک چپ
rmb_down = False  # وضعیت نگه‌داشتن کلیک راست

def mouse_down(btn):  # فشردن یکباره‌ی دکمه اگر قبلاً نگه‌داشته نشده
    global lmb_down, rmb_down
    if btn == 'left' and not lmb_down:
        pdi.mouseDown(button='left')  # نگه‌داشتن کلیک چپ
        lmb_down = True
    elif btn == 'right' and not rmb_down:
        pdi.mouseDown(button='right')  # نگه‌داشتن کلیک راست
        rmb_down = True

def mouse_up(btn):  # رها کردن دکمه اگر در حال نگه‌داشتن است
    global lmb_down, rmb_down
    if btn == 'left' and lmb_down:
        pdi.mouseUp(button='left')  # رها کردن کلیک چپ
        lmb_down = False
    elif btn == 'right' and rmb_down:
        pdi.mouseUp(button='right')  # رها کردن کلیک راست
        rmb_down = False

def set_shoot(state: bool):  # مدیریت شوت (کلیک چپ نگه‌داشتنی)
    if state: mouse_down('left')
    else:     mouse_up('left')

def set_aim(state: bool):  # مدیریت ایم (کلیک راست نگه‌داشتنی)
    if state: mouse_down('right')
    else:     mouse_up('right')


# Mediapipe Hands

mp_hands = mp.solutions.hands  # ماژول دست
mp_draw  = mp.solutions.drawing_utils  # ابزار رسم لندمارک برای دیباگ

hands = mp_hands.Hands(  # ایجاد مدل دست
    max_num_hands=1,  # فقط یک دست
    model_complexity=0,  # مدل سریع‌تر (0) برای FPS بهتر
    min_detection_confidence=0.6,  # آستانه‌ی تشخیص
    min_tracking_confidence=0.6  # آستانه‌ی رهگیری
)


# ابزارها

def ema(prev, cur, a):  # فیلتر EMA ساده
    return cur if prev is None else (a*cur + (1-a)*prev)

def clamp(v, lo, hi):  # بستن مقدار بین کران‌ها
    return max(lo, min(hi, v))

def count_fingers_open(lm, handed_label):  # تشخیص باز/بسته بودن انگشت‌ها
    thumb_tip = lm[4]   # نوک شست
    thumb_ip  = lm[3]   # مفصل میانی شست
    # شست: بسته به Left/Right بودن دست در تصویر
    thumb_open = thumb_tip.x < thumb_ip.x if handed_label == 'Right' else thumb_tip.x > thumb_ip.x
    # سایر انگشت‌ها: نوک بالاتر از مفصل پایین‌تر ⇒ باز
    index_open  = lm[8].y  < lm[6].y
    middle_open = lm[12].y < lm[10].y
    ring_open   = lm[16].y < lm[14].y
    pinky_open  = lm[20].y < lm[18].y
    return [thumb_open, index_open, middle_open, ring_open, pinky_open]

# دوربین

cap = cv2.VideoCapture(CAM_INDEX)  # بازکردن وبکم
cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_W)  # تنظیم عرض
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_H)  # تنظیم ارتفاع
cv2.setUseOptimized(True)  # فعال‌سازی بهینه‌سازی‌های OpenCV

# وضعیت‌های فیلتر و FPS

pos_hist_x, pos_hist_y = deque(maxlen=MA_WINDOW), deque(maxlen=MA_WINDOW)  # صف برای میانگین‌گیری موقعیت
prev_pos_avg_x, prev_pos_avg_y = None, None  # میانگین موقعیت فریم قبلی
pos_ema_x, pos_ema_y = None, None  # EMA موقعیت
delta_ema_x, delta_ema_y = None, None  # EMA دلتا برای نرمی سرعت
frac_accum_x, frac_accum_y = 0.0, 0.0  # انباشت کسری‌ها تا از بین رفتن لرزش ناشی از گرد کردن
prev_time = time.perf_counter()  # زمان فریم قبلی برای محاسبه FPS
fps_ema = None  # EMA برای FPS جهت نمایش پایدار

try:
    while True:  # حلقه‌ی اصلی
        ok, frame = cap.read()  # خواندن فریم از وبکم
        if not ok:  # اگر فریمی نیامد، خارج شو
            break

        frame = cv2.flip(frame, 1)  # آینه‌ای کردن تصویر برای تطبیق شهودی
        rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)  # تبدیل BGR به RGB برای Mediapipe
        res   = hands.process(rgb)  # اجرای مدل Mediapipe روی فریم

        aim_gesture = False  # پیش‌فرض: ایم غیرفعال
        shoot_gesture = False  # پیش‌فرض: شوت غیرفعال

        if res.multi_hand_landmarks:  # اگر دستی دیده شد
            hand_lms = res.multi_hand_landmarks[0]  # نخستین دست
            lm = hand_lms.landmark  # لیست ۲۱ لندمارک

            # تعیین Left/Right برای تشخیص وضعیت شست
            handed_label = 'Right'  # پیش‌فرض
            if res.multi_handedness:
                handed_label = res.multi_handedness[0].classification[0].label  # 'Left' یا 'Right'

            # ژست‌ها: بر اساس باز/بسته بودن انگشت‌ها
            thumb_open, index_open, middle_open, ring_open, pinky_open = count_fingers_open(lm, handed_label)  # وضعیت انگشت‌ها
            index_closed = not index_open  # اشاره بسته؟
            four_closed  = (not index_open) and (not middle_open) and (not ring_open) and (not pinky_open)  # چهار انگشت (بدون شست) بسته؟

            # اولویت: اگر چهار انگشت بسته ⇒ ایم؛ وگرنه اگر فقط اشاره بسته ⇒ شلیک
            aim_gesture = four_closed  # ایم با چهار انگشت بسته
            shoot_gesture = index_closed and not four_closed  # شلیک با اشاره‌ی تنها

            # --- حرکت همیشه فعال با لندمارک 5 ---
            x_pix = lm[5].x * FRAME_W  # مختصات x لندمارک ۵ در پیکسل فریم
            y_pix = lm[5].y * FRAME_H  # مختصات y لندمارک ۵ در پیکسل فریم

            # 1) EMA موقعیت برای حذف نویز لحظه‌ای
            pos_ema_x = ema(pos_ema_x, x_pix, POS_EMA_ALPHA)  # EMA روی x
            pos_ema_y = ema(pos_ema_y, y_pix, POS_EMA_ALPHA)  # EMA روی y

            # 2) میانگین‌گیری پنجره‌ای روی EMA موقعیت (نرم‌تر کردن بیشتر)
            pos_hist_x.append(pos_ema_x)  # افزودن x به صف
            pos_hist_y.append(pos_ema_y)  # افزودن y به صف
            pos_avg_x = sum(pos_hist_x) / len(pos_hist_x)  # میانگین x
            pos_avg_y = sum(pos_hist_y) / len(pos_hist_y)  # میانگین y

            # 3) محاسبه دلتا نسبت به میانگین فریم قبلی (حرکت نسبی دست)
            if prev_pos_avg_x is None:  # اولین فریم: دلتا 0
                dx_raw, dy_raw = 0.0, 0.0
            else:
                dx_raw = pos_avg_x - prev_pos_avg_x  # تغییر x
                dy_raw = pos_avg_y - prev_pos_avg_y  # تغییر y

            prev_pos_avg_x, prev_pos_avg_y = pos_avg_x, pos_avg_y  # ذخیره برای فریم بعدی

            # 4) حذف نویز ریز با ناحیه سکون
            if abs(dx_raw) < DEADZONE_PX: dx_raw = 0.0  # حذف دلتاهای خیلی کوچک
            if abs(dy_raw) < DEADZONE_PX: dy_raw = 0.0  # حذف دلتاهای خیلی کوچک

            # 5) EMA روی دلتا برای نرم کردن سرعت حرکت (کاهش لرزش‌های ناگهانی)
            delta_ema_x = ema(delta_ema_x, dx_raw, DELTA_EMA_ALPHA)  # EMA دلتا x
            delta_ema_y = ema(delta_ema_y, dy_raw, DELTA_EMA_ALPHA)  # EMA دلتا y

            # 6) اعمال حساسیت و وارونگی محور Y در صورت نیاز
            move_x_f = delta_ema_x * SENS_X  # مقیاس‌دهی افقی
            move_y_f = delta_ema_y * SENS_Y  # مقیاس‌دهی عمودی
            if INVERT_Y:  # اگر وارونگی فعال است
                move_y_f = -move_y_f  # برعکس کردن محور عمودی

            # 7) انباشت کسری‌ها برای جلوگیری از پرش ناشی از گرد کردن به عدد صحیح
            frac_accum_x += move_x_f  # افزودن به انباشت x
            frac_accum_y += move_y_f  # افزودن به انباشت y
            move_x = int(clamp(frac_accum_x, -MAX_REL, MAX_REL))  # گرفتن بخش صحیح با محدودیت
            move_y = int(clamp(frac_accum_y, -MAX_REL, MAX_REL))  # گرفتن بخش صحیح با محدودیت
            frac_accum_x -= move_x  # نگه‌داشتن بخش کسری برای فریم بعد
            frac_accum_y -= move_y  # نگه‌داشتن بخش کسری برای فریم بعد

            # 8) ارسال حرکت نسبی ماوس به بازی (کاملاً سازگار با بازی‌ها)
            if move_x != 0 or move_y != 0:  # اگر حرکتی هست
                pdi.moveRel(move_x, move_y)  # حرکت نسبی روی صفحه (پیکسل صفحه)

            # 9) اعمال نگه‌داشتن Aim/Shoot طبق ژست‌ها
            set_aim(aim_gesture)  # ایم (RMB hold)
            set_shoot(shoot_gesture)  # شوت (LMB hold)

            # 10) رسم لندمارک و متن دیباگ
            if SHOW_DEBUG:
                mp_draw.draw_landmarks(frame, hand_lms, mp_hands.HAND_CONNECTIONS)  # رسم اسکلت دست
                dbg = []  # لیست پیام‌ها
                dbg.append(f"SensX:{SENS_X:.2f} SensY:{SENS_Y:.2f}")  # حساسیت
                dbg.append(f"InvertY:{'ON' if INVERT_Y else 'OFF'}")  # وضعیت وارونگی
                if fps_ema is not None: dbg.append(f"FPS:{fps_ema:.1f}")  # FPS تقریبی
                if aim_gesture:   dbg.append("AIM (RMB HOLD)")  # وضعیت ایم
                if shoot_gesture: dbg.append("SHOOT (LMB HOLD)")  # وضعیت شوت
                cv2.putText(frame, " | ".join(dbg), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0,255,0), 2)  # چاپ متن

        else:  # اگر دست دیده نشد
            set_aim(False)  # رها کردن کلیک راست برای ایمنی
            set_shoot(False)  # رها کردن کلیک چپ برای ایمنی
            if SHOW_DEBUG:
                cv2.putText(frame, "No hand", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,0,255), 2)  # پیام عدم دست

        # محاسبه FPS با EMA برای نمایش پایدارتر
        now = time.perf_counter()  # زمان فعلی
        dt = now - prev_time  # اختلاف زمان
        prev_time = now  # بروزرسانی زمان قبلی
        if dt > 0:  # جلوگیری از تقسیم بر صفر
            cur_fps = 1.0 / dt  # FPS لحظه‌ای
            fps_ema = cur_fps if fps_ema is None else (0.1*cur_fps + 0.9*fps_ema)  # EMA روی FPS

        # نمایش تصویر
        cv2.imshow("Hand -> Smooth Mouse (LM5, Smoothing+Inertia)", frame)  # نمایش پنجره

        # مدیریت کلیدهای کنترلی
        key = cv2.waitKey(1) & 0xFF  # خواندن کلید
        if key == 27:  # ESC ⇒ خروج
            break
        elif key in (ord('+'), ord('=')):  # + یا = ⇒ افزایش حساسیت هر دو محور
            SENS_X = clamp(SENS_X * 1.10, 0.05, 20.0)  # افزایش X
            SENS_Y = clamp(SENS_Y * 1.10, 0.05, 20.0)  # افزایش Y
        elif key in (ord('-'), ord('_')):  # - یا _ ⇒ کاهش حساسیت هر دو محور
            SENS_X = clamp(SENS_X * 0.90, 0.05, 20.0)  # کاهش X
            SENS_Y = clamp(SENS_Y * 0.90, 0.05, 20.0)  # کاهش Y
        elif key in (ord('i'), ord('I')):  # I ⇒ وارونگی عمودی
            INVERT_Y = not INVERT_Y  # تغییر وضعیت INVERT_Y
        elif key == ord(']'):  # ] ⇒ افزایش حساسیت محور X
            SENS_X = clamp(SENS_X * 1.10, 0.05, 20.0)  # افزایش X
        elif key == ord('['):  # [ ⇒ کاهش حساسیت محور X
            SENS_X = clamp(SENS_X * 0.90, 0.05, 20.0)  # کاهش X
        elif key == ord("'"):  # ' ⇒ افزایش حساسیت محور Y
            SENS_Y = clamp(SENS_Y * 1.10, 0.05, 20.0)  # افزایش Y
        elif key == ord(';'):  # ; ⇒ کاهش حساسیت محور Y
            SENS_Y = clamp(SENS_Y * 0.90, 0.05, 20.0)  # کاهش Y
        elif key in (ord('r'), ord('R')):  # R ⇒ ریست فیلترها (اگر دریفت حس شد)
            pos_hist_x.clear(); pos_hist_y.clear()  # پاک‌سازی صف‌ها
            pos_ema_x = pos_ema_y = None  # ریست EMA موقعیت
            delta_ema_x = delta_ema_y = None  # ریست EMA دلتا
            prev_pos_avg_x = prev_pos_avg_y = None  # ریست میانگین قبلی
            frac_accum_x = frac_accum_y = 0.0  # ریست کسری‌ها

except KeyboardInterrupt:  # خروج با Ctrl+C
    pass
finally:
    # ایمن‌سازی خروج (رها کردن دکمه‌ها و بستن منابع)
    set_aim(False)  # رها کردن راست
    set_shoot(False)  # رها کردن چپ
    cap.release()  # آزاد کردن دوربین
    cv2.destroyAllWindows()  # بستن پنجره‌ها


from ursina import *
import random, math

app = Ursina()

window.exit_button.visible = False  # موس قفل در پنجره

# --- صدا ---
pop_sound = Audio('assets/pop.wav', autoplay=False)

# --- امتیاز ---
score = 0
score_text = Text(text=f"Score: {score}", position=(-0.85, 0.45), scale=2)

# --- آسمان و زمین ---
Sky()
ground = Entity(model='plane', scale=(200,1,200), color=color.light_gray, collider='box')

# --- بادکنک‌ها ---
balloons = []

def create_balloon():
    """ایجاد بادکنک + رشته"""
    colors = [color.red, color.green, color.blue, color.yellow, color.pink, color.orange]
    angle = random.uniform(0, 360)
    distance = random.uniform(8, 20)
    x = distance * math.cos(math.radians(angle))
    z = distance * math.sin(math.radians(angle))

    balloon = Entity(model='sphere', color=random.choice(colors),
                     scale=1.2, position=(x, random.uniform(6, 12), z),
                     collider='sphere')

    string = Entity(model='cube', scale=(0.05, balloon.y, 0.05),
                    position=(balloon.x, balloon.y/2, balloon.z), color=color.black)

    balloons.append((balloon, string))

# --- بازیکن اول شخص ---
player = FirstPersonController(speed=5, collider='box')
player.gravity = 0.0   # زمین داریم، نیاز به پرش نیست
camera.parent = player
camera.position = (0,1.7,0)

# --- دست + سوزن ---
hand = Entity(model='cube', scale=(0.05,0.05,0.8),
              color=color.azure, position=(0.3,-0.3,1.5),
              parent=camera, collider='box')

# --- بادکنک اولیه ---
for _ in range(15):
    create_balloon()

sensitivity = 80   # حساسیت موس
hand_sway = 0.003  # میزان حرکت دست با موس

def update():
    global score

    # حرکت موس = چرخش دوربین
    camera.rotation_y += mouse.velocity[0] * sensitivity
    camera.rotation_x -= mouse.velocity[1] * sensitivity
    camera.rotation_x = clamp(camera.rotation_x, -80, 80)

    # حرکت دست همراه موس (sway)
    hand.x = 0.3 + mouse.velocity[0] * hand_sway
    hand.y = -0.3 + mouse.velocity[1] * hand_sway

    # ایجاد بادکنک جدید گهگاهی
    if random.random() < 0.01 and len(balloons) < 30:
        create_balloon()

    # حرکت بادکنک‌ها
    for balloon, string in balloons[:]:
        balloon.y -= 0.2 * time.dt
        string.scale_y = balloon.y/2
        string.y = balloon.y/2

        if balloon.y <= 0:
            score -= 1
            score_text.text = f"Score: {score}"
            destroy(balloon)
            destroy(string)
            balloons.remove((balloon, string))

# --- ترکاندن بادکنک ---
def input(key):
    global score
    if key == 'left mouse down':
        hand.animate_position((hand.x, hand.y, 1.0), duration=0.1, curve=curve.linear)
        for balloon, string in balloons[:]:
            if hand.intersects(balloon).hit:
                score += 1
                score_text.text = f"Score: {score}"
                destroy(balloon)
                destroy(string)
                balloons.remove((balloon, string))
                pop_sound.play()
    if key == 'left mouse up':
        hand.animate_position((0.3,-0.3,1.5), duration=0.1, curve=curve.linear)

app.run()
