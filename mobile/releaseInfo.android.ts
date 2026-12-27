import { isEmbeddedLaunch, isEnabled, runtimeVersion, updateId } from "expo-updates";

// Public build identifiers only. No session, device or account information.
export const releaseInfo = isEnabled && runtimeVersion
  ? "Backsy " + runtimeVersion + (isEmbeddedLaunch || !updateId ? "" : " · Update " + updateId.slice(0, 8))
  : null;

if (releaseInfo) console.info("Backsy release", releaseInfo);
