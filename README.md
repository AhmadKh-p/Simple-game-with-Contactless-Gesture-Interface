# **HandGesture Gaming Mouse Control**

A smart gesture controller that uses hand movements to control the mouse in games and interactive environments.

## 📝 Project Summary

This project is a complete motion control system that:
1. **Detects hand gestures** using MediaPipe
2. **Controls the computer mouse** with natural hand movements
3. **Controls a 3D game** in the Ursina environment
4. **Advanced filtering** for smooth and precise movements

## 🎮 Key Features

### 🖐️ Gesture-Based Mouse Control
- Detection of 21 key hand landmarks
- Mouse movement using hand reference points
- EMA and moving average filters for smooth motion
- Adjustable sensitivity and axis inversion

### 🎯 Control Gestures
- **Shoot**: Close index finger
- **Aim**: Close four fingers (except thumb)
- Support for mouse button hold

### 🕹️ Interactive 3D Game
- Game environment with Ursina engine
- Shooting balloons with hand gestures
- Scoring system
- First-person movement with mouse control

## 🛠️ Technologies

| Technology | Purpose |
|------------|---------|
| **OpenCV** | Image processing and webcam management |
| **MediaPipe** | Hand landmark detection |
| **pydirectinput** | Game-compatible mouse control |
| **Ursina** | 3D game engine |
| **Python 3.7+** | Main programming language |

## 📁 Project Structure

```
HandGesture-Gaming-Mouse/
├── main.py                 # Main project code
├── requirements.txt        # Dependencies
├── README.md              # This file
└── assets/                # Game resources
    └── pop.wav            # Balloon pop sound
```

## 🔧 Installation & Setup

### Prerequisites
- Python 3.7 or higher
- Active webcam
- Windows (for pydirectinput)

### Install Dependencies
```bash
pip install opencv-python mediapipe pydirectinput ursina
```

### Run the Project
```bash
python main.py
```

## 🎛️ Keyboard Controls

| Key | Function |
|-----|----------|
| **ESC** | Exit program |
| **+ / =** | Increase sensitivity |
| **- / _** | Decrease sensitivity |
| **I** | Invert Y-axis |
| **[ / ]** | Adjust X-axis sensitivity |
| **; / '** | Adjust Y-axis sensitivity |
| **R** | Reset filters |

## ⚙️ Configurable Settings

### General Settings
```python
CAM_INDEX = 0              # Webcam number
FRAME_W, FRAME_H = 640, 480 # Resolution
SHOW_DEBUG = True          # Show debug information
```

### Motion Smoothing Settings
```python
POS_EMA_ALPHA = 0.40       # Position smoothing factor
DELTA_EMA_ALPHA = 0.60     # Velocity smoothing factor
MA_WINDOW = 4              # Moving average window
DEADZONE_PX = 1.5          # Dead zone threshold
```

### Sensitivity Settings
```python
SENS_X = 1.8              # Horizontal sensitivity
SENS_Y = 1.8              # Vertical sensitivity
MAX_REL = 30              # Maximum movement per frame
INVERT_Y = False          # Y-axis inversion
```

## 🎮 Balloon Game

The game section includes:
- 3D first-person environment
- Moving colorful balloons
- Scoring system
- Physics collision
- Sound effects

### Game Controls
- **Mouse movement**: Camera rotation
- **Left click**: Shoot balloons
- **Hand movement**: Indirect control in webcam section

## 🚀 Applications

1. **First-Person Games (FPS)**
2. **Educational simulations**
3. **Gesture-based user interfaces**
4. **Remote control systems**
5. **Accessibility for people with mobility limitations**

## 🤝 Contribution

Contributions via Pull Requests are welcome. Please before submitting a PR:
1. Align your code with PEP8 standards
2. Add necessary tests
3. Update documentation

## 📄 License

This project is released under the MIT License.

## ⚠️ Limitations

- Requires adequate lighting for hand detection
- Optimal performance on Windows
- Requires webcam with suitable frame rate

## 📞 Support

To report bugs or suggest new features, please create a new Issue.

---

**Note**: This project has educational and research purposes and requires further development for commercial use.

## 🏗️ Developers

- AI Assistant Development Team

**Last Update**: 2024

---

By running this project, elevate your computer control to a new level of gestural interaction! 🎮✨

---

## 🤔 **Is This Augmented Reality?**

### ✅ **Similarities with Augmented Reality (AR):**
1. **Integration of real and virtual worlds**: The webcam captures your real hand movements and converts them into virtual input (mouse movement).
2. **Natural interaction**: Uses natural hand gestures to control the virtual environment.
3. **Real-time processing**: Like AR systems, image processing happens in real-time.

### ❌ **Key Differences from Classic AR:**
1. **No simultaneous reality-virtuality display**: In true AR, virtual elements are overlaid on real images (via AR glasses or screen display). This project only shows the webcam image without added virtual graphical elements.
2. **Lack of spatial tracking**: Advanced AR systems track the user's position in 3D space, while this project only detects 2D hand movements.
3. **No spatial registration**: In AR, virtual objects are precisely placed in correct real-world locations. This project lacks this capability.

### 🏷️ **More Accurate Terminology:**

1. **Computer Vision-based Gesture Controller**
2. **Contactless Gesture Interface**
3. **Hand Gesture Recognition System for Human-Computer Interaction**
4. **Hand Gesture-based Virtual Mouse**
5. **Simple Interactive AR** (if you want to emphasize the AR aspect)

**Conclusion**: Technically, this is more of a **"Gesture-based Interface System"** than full AR, but it can be considered **"Basic AR"** or **"Early-stage AR"**. The chosen name **"HandGesture-Gaming-Mouse"** accurately describes the project's purpose.