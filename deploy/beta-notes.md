Install Beta 11 over Beta 10 to enable automatic updates. Backsy downloads compatible fixes in the background on startup and applies them on a later cold launch. Changes to native code or permissions still require an APK update.

Backsy is a personal refund tracker for Android. This is an early test build distributed directly, outside Google Play.

In Profile → Privacy & data you can manage Gmail, disable the saved dashboard preview and open a private account deletion request. Clearing Gmail review data pauses monitoring and keeps saved refunds.

Import an individual email or screenshot without connecting Gmail. Google verification is pending. Gmail access may be limited.

Gmail discovery supports automatic return after consent, an initial 30-day scan, and optional monitoring. Keep the app open during sign-in. Use the browser code if automatic return is unavailable.

Optional automatic updates can track new refunds and matching credits. Review or undo changes in your activity history. Remote push alerts remain off.

### Try it
1. Download the attached **Backsy-1.0.0-beta.11.apk** on your Android phone. The source archives are for developers.
2. Open the APK. If Android asks, allow installation for the app that opened this file only if you trust this release. Turn that permission off again after installing.
3. Sign in or create an account, then add a fictional refund. Record ₹750 received against a ₹2,000 refund and check that ₹1,250 remains outstanding.

Sample records are now exclusive to the [web demo](https://backsy-refunds.vercel.app/demo). Signing in uses a hosted service and saves account records to the cloud. Use fictional test data only. Gemini is optional and sends selected content to Google. Use Forgot password to request a reset link. The app stores a read-only summary in secure storage for up to 24 hours. Gemini failures fall back to the standard reader. The server can take a minute to wake up. No Expo Go installation is required.

### Feedback
[Open a public GitHub issue](https://github.com/786-aquib/Track-Refunds/issues/new). Include the Android version, steps and expected result. Never post personal information, real transactions, order IDs, account details or private screenshots.

The attached checksum is for verifying the APK download. [Privacy policy](https://backsy-refunds.vercel.app/privacy) · [Terms](https://backsy-refunds.vercel.app/terms) · [Deletion requests](https://backsy-refunds.vercel.app/delete-account)
