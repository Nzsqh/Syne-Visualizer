/* Syne Visualizer — interface strings (English / Français) */
(function () {
  const STR = {
    en: {
      minimize: "Minimize", close: "Close (Syne keeps running)", lang_title: "Language",
      nothing: "Nothing playing", start_spotify: "Play something on Spotify or Deezer",
      prev: "Previous", playpause: "Play / pause", next: "Next",
      style: "Style", style_hint: "Pick a look. Every tile reacts to what's playing right now.",
      placement: "Placement", viz_pos: "Visualizer position", left: "Left", center: "Center", right: "Right", bottom: "Bottom", auto: "Auto",
      size: "Size", show_info: "Title and progress under the cover",
      lyrics: "Lyrics", show_lyrics: "Show synced lyrics", lyrics_pos: "Position",
      karaoke: "Word-by-word gradient fill", karaoke_sub: "Words light up along the line, in the cover's colors.",
      text_size: "Text size",
      learn: "Learn the exact sync of every song",
      learn_sub: "On the first listen, Syne records the sound and aligns every word on the voice. From the next listen on, it's spot on. Only the timing is kept.",
      latency: "Audio output latency", latency_sub: "Voicemeeter, Bluetooth headphones… If lyrics always arrive too early, raise this.",
      calibrate: "Auto-sync", calibrate_sub: "While listening, press <b>Ctrl+Alt+S</b> right when you hear a line start: the song re-syncs on it.",
      calibrate_btn: "Sync now",
      fine: "Fine-tune this song", fine_sub: "Ctrl+Alt+Page Up/Down (or numpad − / +), Ctrl+Alt+0 (numpad) to reset",
      earlier: "Earlier", later: "Later", reset: "Back to original",
      missing: "Lyrics not found?", missing_sub: "Drop an \"Artist - Title.lrc\" file in the folder, then reload.",
      open_folder: "Open folder", reload: "Reload",
      translation: "Translation", translate: "Translate each line into English",
      tr_idle: "Songs already in English aren't translated.",
      deepl: "DeepL key (optional)", deepl_sub: "Without a key: MyMemory, about 2–3 songs a day. With a DeepL API Free key: better quality, 500,000 characters a month.",
      save: "Save", key_saved: "Key saved ✓",
      color: "Color", tint: "Visualizer tint", from_cover: "From cover", custom: "Custom",
      background: "Background", wallpaper: "Wallpaper", blurred: "Blurred cover", custom_img: "Custom image", black: "Black",
      your_img: "Your image (jpg, png, gif, webp)", choose_img: "Choose an image…", dim: "Dim the background",
      reactivity: "Reactivity", sensitivity: "Visualizer sensitivity",
      system: "System", autostart: "Start Syne with Windows", gone: "Wallpaper disappeared?", reattach: "Put the wallpaper back",
      quit_label: "Fully close Syne", quit: "Quit",
      audio_live: "Live audio", audio_sim: "Simulated audio",
      lyr_ok: "Lyrics found", lyr_loading: "Searching lyrics…", lyr_none: "No lyrics", lyr: "Lyrics",
      learn_done: "Sync learned ✓", learn_proc: "Learning…", learn_queued: "Learning queued…",
      learn_rec: "Listening ({n} %)", learn_fail: "Learning failed", learn_est: "Estimated sync", learn_off: "Learning off",
      tr_loading: "Translating…", tr_ok: "Translation ready ✓", tr_same: "This song is already in English.",
      tr_quota: "Daily MyMemory quota reached: add a DeepL key or try again tomorrow.", tr_error: "Translation failed.", tr_wait: "Waiting for lyrics…",
      waiting: "Waiting for music…",
      toast_reset: "Lyrics sync: original", toast_later: "Lyrics delayed by {n} s", toast_earlier: "Lyrics advanced by {n} s",
      styles: { halo: "Halo", ring: "Ring", bars: "Bars", mirror: "Mirror", blocks: "Blocks", wave: "Wave", aurora: "Aurora" },
    },
    fr: {
      minimize: "Réduire", close: "Fermer (Syne reste actif)", lang_title: "Langue",
      nothing: "Rien ne joue", start_spotify: "Lance une musique sur Spotify ou Deezer",
      prev: "Précédent", playpause: "Lecture / pause", next: "Suivant",
      style: "Style", style_hint: "Choisis un look. Chaque tuile réagit à ce qui joue en ce moment.",
      placement: "Placement", viz_pos: "Position du visualiseur", left: "Gauche", center: "Centre", right: "Droite", bottom: "Bas", auto: "Auto",
      size: "Taille", show_info: "Titre et progression sous la pochette",
      lyrics: "Paroles", show_lyrics: "Afficher les paroles synchronisées", lyrics_pos: "Emplacement",
      karaoke: "Remplissage mot par mot en dégradé", karaoke_sub: "Les mots s'allument au fil de la ligne, aux couleurs de la pochette.",
      text_size: "Taille du texte",
      learn: "Apprendre la synchro exacte de chaque morceau",
      learn_sub: "À la première écoute, Syne enregistre le son et cale chaque mot sur la voix. Dès l'écoute suivante, c'est parfait. Rien n'est gardé à part le minutage.",
      latency: "Latence de ta sortie audio", latency_sub: "Voicemeeter, casque Bluetooth… Si les paroles arrivent toujours trop tôt, monte ce réglage.",
      calibrate: "Calage automatique", calibrate_sub: "Pendant l'écoute, appuie sur <b>Ctrl+Alt+S</b> pile quand tu entends une ligne commencer : le morceau se recale dessus.",
      calibrate_btn: "Caler maintenant",
      fine: "Réglage fin pour ce morceau", fine_sub: "Ctrl+Alt+Page préc./suiv. (ou pavé num. − / +), Ctrl+Alt+0 (pavé) pour revenir",
      earlier: "Plus tôt", later: "Plus tard", reset: "Revenir à l'origine",
      missing: "Paroles introuvables ?", missing_sub: "Dépose un fichier « Artiste - Titre.lrc » dans le dossier, puis recharge.",
      open_folder: "Ouvrir le dossier", reload: "Recharger",
      translation: "Traduction", translate: "Traduire en français sous chaque ligne",
      tr_idle: "Les chansons déjà en français ne sont pas traduites.",
      deepl: "Clé DeepL (facultatif)", deepl_sub: "Sans clé : MyMemory, environ 2-3 chansons par jour. Avec une clé DeepL API Free : meilleure qualité, 500 000 caractères par mois.",
      save: "Enregistrer", key_saved: "Clé enregistrée ✓",
      color: "Couleur", tint: "Teinte du visualiseur", from_cover: "Selon la pochette", custom: "Perso",
      background: "Fond", wallpaper: "Fond d'écran", blurred: "Pochette floutée", custom_img: "Image perso", black: "Noir",
      your_img: "Ton image (jpg, png, gif, webp)", choose_img: "Choisir une image…", dim: "Assombrir le fond",
      reactivity: "Réactivité", sensitivity: "Sensibilité du visualiseur",
      system: "Système", autostart: "Lancer Syne au démarrage de Windows", gone: "Le fond d'écran a disparu ?", reattach: "Replacer le fond d'écran",
      quit_label: "Fermer complètement Syne", quit: "Quitter",
      audio_live: "Audio en direct", audio_sim: "Audio simulé",
      lyr_ok: "Paroles trouvées", lyr_loading: "Recherche des paroles…", lyr_none: "Pas de paroles", lyr: "Paroles",
      learn_done: "Synchro apprise ✓", learn_proc: "Apprentissage en cours…", learn_queued: "Apprentissage en attente…",
      learn_rec: "Écoute en cours ({n} %)", learn_fail: "Apprentissage échoué", learn_est: "Synchro estimée", learn_off: "Apprentissage coupé",
      tr_loading: "Traduction en cours…", tr_ok: "Traduction prête ✓", tr_same: "Ce morceau est déjà en français.",
      tr_quota: "Quota MyMemory du jour atteint : ajoute une clé DeepL ou réessaie demain.", tr_error: "La traduction a échoué.", tr_wait: "En attente de paroles…",
      waiting: "En attente de musique…",
      toast_reset: "Synchro des paroles : d'origine", toast_later: "Paroles retardées de {n} s", toast_earlier: "Paroles avancées de {n} s",
      styles: { halo: "Halo", ring: "Anneau", bars: "Barres", mirror: "Miroir", blocks: "Blocs", wave: "Onde", aurora: "Aurora" },
    },
  };
  let lang = "en";
  const I18N = {
    get lang() { return lang; },
    set(l) { lang = STR[l] ? l : "en"; document.documentElement.lang = lang; },
    t(key, vars) {
      let s = (STR[lang] && STR[lang][key]) ?? STR.en[key] ?? key;
      if (vars) for (const k in vars) s = s.replace("{" + k + "}", vars[k]);
      return s;
    },
    num(v, digits = 2) { const s = (+v).toFixed(digits); return lang === "fr" ? s.replace(".", ",") : s; },
    styleName(id) { return (STR[lang].styles || STR.en.styles)[id] || id; },
    /* applique les traductions aux éléments marqués data-i18n / data-i18n-html / data-i18n-title */
    apply(root = document) {
      root.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = I18N.t(el.dataset.i18n); });
      root.querySelectorAll("[data-i18n-html]").forEach((el) => { el.innerHTML = I18N.t(el.dataset.i18nHtml); });
      root.querySelectorAll("[data-i18n-title]").forEach((el) => { el.title = I18N.t(el.dataset.i18nTitle); });
    },
  };
  window.I18N = I18N;
})();
