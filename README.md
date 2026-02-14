# Fire Detection Dashboard

A real-time fire detection system with live webcam monitoring, Firebase integration, and manual/automatic robot control.

## Features

- 🔥 **Real-time Fire Detection** - Uses YOLO model to detect fire from webcam feed
- 📹 **Live Video Streaming** - View webcam feed with detection boxes in real-time
- 🔄 **Automatic/Manual Modes** - Switch between automatic and manual control
- 🎮 **Robot Control** - Manual directional controls (Forward, Backward, Left, Right, Stop)
- 💧 **Spray Control** - Automatic spray activation when fire is detected
- 🔔 **Alert System** - Popup alerts and visual indicators when fire is detected
- 📊 **Activity Logs** - Track all directions and actions
- ☁️ **Firebase Integration** - Real-time data synchronization with Firebase Realtime Database

## Installation

1. Install required packages:
```bash
pip install -r requirements.txt
```

## Running the Application

1. Make sure your webcam is connected

2. Run the Flask application:
```bash
python app.py
```

3. Open your browser and navigate to:
```
http://localhost:5000
```

## How It Works

### Automatic Mode
- When fire is detected, the system automatically:
  - Updates Firebase with Fire = 1
  - Activates spray (Spray = 1)
  - Shows alert popup
  - Logs the detection

### Manual Mode
- Full manual control of:
  - Robot direction (F, B, L, R, S)
  - Spray activation/deactivation
  - You can use keyboard controls:
    - Arrow keys or WASD for movement
    - Space bar to stop

## Firebase Structure

```
Fire_Fighter/
  ├── Fire: 0/1 (fire detection status)
  ├── Spray: 0/1 (spray status)
  ├── direction: "F"/"B"/"L"/"R"/"S" (robot direction)
  ├── Mode: "M"/"A" (Manual/Automatic)
  └── Obstacle: 0/1 (obstacle detection - future use)
```

## Dashboard Features

### Live Camera Feed
- Real-time video with fire detection boxes
- Visual fire alert overlay
- Fire and spray status indicators

### Mode Control
- Toggle between Manual (M) and Automatic (A) modes
- Visual indication of current mode

### Manual Controls
- Directional control buttons
- Spray activation button
- Current direction display
- Keyboard support

### Activity Log
- Shows last 10 actions
- Timestamps for each action
- Auto-scrolling log panel

### Firebase Status
- Connection status indicator
- Last update time
- Real-time synchronization

## Alert System

When fire is detected:
1. Visual alert overlay on video feed
2. Popup alert with sound
3. Status badge changes to red
4. Firebase updated immediately
5. In automatic mode, spray activates

## Technologies Used

- **Backend**: Python Flask
- **AI/ML**: Ultralytics YOLO
- **Computer Vision**: OpenCV
- **Database**: Firebase Realtime Database
- **Frontend**: HTML, CSS, JavaScript
- **Icons**: Font Awesome

## Notes

- Make sure your webcam is properly connected before starting
- Firebase URL is configured in both Flask app and JavaScript
- Model file must be present: `best (3).pt`
- Works with PyTorch 2.6+ with proper weight loading configuration
