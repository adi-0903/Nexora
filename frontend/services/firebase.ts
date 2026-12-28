import { initializeApp, getApp, getApps } from 'firebase/app';

// Firebase client configuration (loaded from EXPO_PUBLIC_* env vars — never hard-coded).
// Note: Firebase client API keys identify the project and should be restricted in Google Cloud Console.
export const firebaseConfig = {
  apiKey: process.env.EXPO_PUBLIC_FIREBASE_API_KEY || '',
  authDomain: process.env.EXPO_PUBLIC_FIREBASE_AUTH_DOMAIN || '',
  projectId: process.env.EXPO_PUBLIC_FIREBASE_PROJECT_ID || '',
  storageBucket: process.env.EXPO_PUBLIC_FIREBASE_STORAGE_BUCKET || '',
  messagingSenderId: process.env.EXPO_PUBLIC_FIREBASE_MESSAGING_SENDER_ID || '',
  appId: process.env.EXPO_PUBLIC_FIREBASE_APP_ID || '',
  measurementId: process.env.EXPO_PUBLIC_FIREBASE_MEASUREMENT_ID || '',
};

// Initialize Firebase (only for FCM push notifications when configured)
const isConfigured = Boolean(firebaseConfig.apiKey && firebaseConfig.projectId && firebaseConfig.appId);
const app = isConfigured
  ? (getApps().length === 0 ? initializeApp(firebaseConfig) : getApp())
  : null;

if (isConfigured) {
  console.log('Firebase initialized (FCM only)');
} else {
  console.warn('Firebase env vars not set; skipping FCM client initialization.');
}

export { app };
export default app;
