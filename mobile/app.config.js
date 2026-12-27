module.exports = ({ config }) => {
  const projectId = process.env.EXPO_PUBLIC_EAS_PROJECT_ID;
  if (!projectId) return config;
  if (projectId !== config.extra.eas.projectId)
    throw new Error("Push project must match Backsy's Expo project.");
  return {
    ...config,
    extra: { ...config.extra, eas: { projectId } },
    ios: {
      ...config.ios,
      googleServicesFile: process.env.GOOGLE_SERVICES_PLIST || "./GoogleService-Info.plist",
    },
    android: {
      ...config.android,
      googleServicesFile: process.env.GOOGLE_SERVICES_FILE || "./google-services.json",
    },
    plugins: config.plugins.map((entry) =>
      Array.isArray(entry) && entry[0] === "expo-notifications"
        ? [entry[0], { ...entry[1], enableRemoteNotifications: true }]
        : entry,
    ),
  };
};
