# Firebase Realtime Database Setup Instructions

## Step 1: Update Database Rules

1. Go to Firebase Console: https://console.firebase.google.com/
2. Select your project: **waterdetection**
3. Click on **Realtime Database** in the left menu
4. Click on the **Rules** tab
5. Replace the existing rules with:

```json
{
  "rules": {
    ".read": true,
    ".write": true
  }
}
```

6. Click **Publish**

⚠️ **Important**: These rules allow public read/write access. For production, you should implement proper authentication and security rules.

## Step 2: Test Your Connection

1. Open your web browser and press F12 to open Developer Tools
2. Go to the Console tab
3. Load your fire detection dashboard
4. You should see these messages:
   - ✓ "Firebase initialized successfully"
   - ✓ "Firebase connected successfully"
   - ✓ "Firebase data received: {...}"

## Step 3: Test Buttons

1. Try clicking the **Manual/Automatic** mode buttons
2. Try the arrow control buttons (Forward, Left, Right, Backward, Stop)
3. Try the **Activate Spray** button
4. Check the Firebase Console Data tab - you should see the values updating in real-time

## Troubleshooting

If buttons still don't work:
- Check the browser console for error messages
- Verify your internet connection
- Make sure the Firebase scripts are loading (check Network tab in DevTools)
- Clear browser cache and reload the page

## Production Security Rules (Use Later)

For better security, use these rules with Firebase Authentication:

```json
{
  "rules": {
    "Fire_Fighter": {
      ".read": "auth != null",
      ".write": "auth != null"
    }
  }
}
```
