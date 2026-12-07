// «Abrir en py-slowdown»: el enlace de un video de YouTube (youtube.com, youtu.be, music.youtube.com) va por la
// mensajería nativa al puente de py-slowdown (py_slowdown/bridge.py), que se lo da a la ventana: ella baja el audio
// con yt-dlp y lo abre. El botón hace lo mismo con el video que muestra la pestaña.
// En Android no hay py-slowdown ni mensajería nativa: el botón abre una página que lo explica (android.html).
"use strict";

const HOST = "py_slowdown";
const _ = (key, ...args) => browser.i18n.getMessage(key, args);
// The links that get the menu item (*.youtube.com is also youtube.com itself, music. and m.)
const LINKS = ["*://*.youtube.com/*", "*://youtu.be/*", "*://*.youtube-nocookie.com/*"];

async function android() {
  return (await browser.runtime.getPlatformInfo()).os === "android";
}

// El menú lo guarda Firefox: se hace de nuevo al instalar o actualizar la extensión (Android no tiene menús)
browser.runtime.onInstalled.addListener(async (details) => {
  if (await android()) {
    if (details.reason === "install") {
      browser.tabs.create({url: "android.html"});
    }
    return;
  }
  browser.menus.create({id: "open-link", title: _("openLink"), contexts: ["link"], targetUrlPatterns: LINKS});
});

if (browser.menus) {
  browser.menus.onClicked.addListener((info) => {
    if (info.menuItemId === "open-link") {
      openUrl(info.linkUrl);
    }
  });
}

// El botón: el video que muestra la pestaña; en Android, la explicación
browser.action.onClicked.addListener(async (tab) => {
  if (await android()) {
    browser.tabs.create({url: "android.html"});
    return;
  }
  openUrl(tab.url);
});

function notify(text) {
  browser.notifications.create({type: "basic", iconUrl: "icons/py-slowdown-96.png", title: _("name"),
                                message: text});
}

// The link to the bridge; its answer says whether py-slowdown took it (else a notification says why)
async function openUrl(url) {
  if (!url) {
    return;
  }
  let answer;
  try {
    answer = await browser.runtime.sendNativeMessage(HOST, {url});
  } catch (error) {
    notify(_("noBridge"));
    return;
  }
  if (!answer || !answer.ok) {
    notify(_("failed") + ": " + ((answer && answer.error) || "?"));
  }
}
