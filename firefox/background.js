// «Abrir en py-slowdown»: el enlace de un video de YouTube (youtube.com, youtu.be, music.youtube.com), o la página
// de uno, va por la mensajería nativa al puente de py-slowdown (py_slowdown/bridge.py), que se lo da a la ventana:
// ella baja el audio con yt-dlp y lo abre. El botón hace lo mismo con el video que muestra la pestaña.
// En Android no hay py-slowdown ni mensajería nativa: el botón abre una página que lo explica (android.html).
"use strict";

const HOST = "py_slowdown";
const _ = (key, ...args) => browser.i18n.getMessage(key, args);

async function android() {
  return (await browser.runtime.getPlatformInfo()).os === "android";
}

// The links that get the menu item (*.youtube.com is also youtube.com itself, music. and m.)
const LINKS = ["*://*.youtube.com/*", "*://youtu.be/*", "*://*.youtube-nocookie.com/*"];
// Las páginas de un video, donde el elemento va en la página misma (una canción que suena en YouTube Music, un video
// de YouTube): el patrón se compara con la ruta y la consulta, /watch?v=…
const PAGES = ["watch*", "shorts/*", "live/*"].map((path) => `*://*.youtube.com/${path}`);

// El menú lo guarda Firefox: se hace de nuevo al instalar o actualizar la extensión (Android no tiene menús).
// Dos elementos con el mismo texto: uno en los enlaces a YouTube, de cualquier página, y otro en la página de un
// video, fuera de los enlaces (Firefox nunca muestra los dos a la vez: «page» es donde no hay otra cosa).
browser.runtime.onInstalled.addListener(async (details) => {
  if (await android()) {
    if (details.reason === "install") {
      browser.tabs.create({url: "android.html"});
    }
    return;
  }
  browser.menus.create({id: "open-link", title: _("openLink"), contexts: ["link"], targetUrlPatterns: LINKS});
  browser.menus.create({id: "open-page", title: _("openLink"), contexts: ["page"],
                        documentUrlPatterns: PAGES});
});

if (browser.menus) {
  browser.menus.onClicked.addListener((info, tab) => {
    if (info.menuItemId === "open-link") {
      openUrl(info.linkUrl);
    } else if (info.menuItemId === "open-page") {
      openUrl(info.pageUrl || (tab && tab.url));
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
