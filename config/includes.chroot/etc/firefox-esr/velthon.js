// VELTHON: Firefox tuned for small laptops (4 GB of memory, Bay Trail processor)
pref("dom.ipc.processCount", 2);
pref("dom.ipc.processCount.webIsolated", 1);
pref("fission.webContentIsolationStrategy", 0);
pref("browser.tabs.unloadOnLowMemory", true);
pref("browser.sessionstore.interval", 60000);
pref("browser.cache.disk.capacity", 262144);
pref("browser.startup.homepage", "https://duckduckgo.com");
pref("browser.newtabpage.activity-stream.feeds.topsites", true);
pref("browser.newtabpage.activity-stream.showSponsored", false);
pref("browser.newtabpage.activity-stream.showSponsoredTopSites", false);
pref("media.hardware-video-decoding.enabled", true);
pref("media.ffmpeg.vaapi.enabled", true);
pref("gfx.webrender.all", true);
pref("toolkit.cosmeticAnimations.enabled", false);
pref("browser.download.useDownloadDir", true);
// VELTHON security & privacy defaults (people can still change them in Firefox settings)
pref("dom.security.https_only_mode", true);
pref("dom.security.https_only_mode_ever_enabled", true);
pref("privacy.trackingprotection.enabled", true);
pref("privacy.trackingprotection.socialtracking.enabled", true);
pref("privacy.globalprivacycontrol.enabled", true);
pref("browser.safebrowsing.malware.enabled", true);
pref("browser.safebrowsing.phishing.enabled", true);
pref("datareporting.healthreport.uploadEnabled", false);
pref("datareporting.policy.dataSubmissionEnabled", false);
pref("toolkit.telemetry.enabled", false);
pref("toolkit.telemetry.unified", false);
pref("app.shield.optoutstudies.enabled", false);
pref("signon.management.page.breach-alerts.enabled", true);
pref("network.cookie.cookieBehavior", 5);
pref("browser.shell.checkDefaultBrowser", false);   // never asks to be the default; choose in Settings › Default apps
