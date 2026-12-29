// Helper per il collaudo nel browser: window.qa. Si perdono a ogni ricarica della pagina, si rimettono con
//   eval(await (await fetch('http://127.0.0.1:8799/helpers.js')).text())
// Quell'eval carica solo questo file, da serve_files.py su questo computer: non va usato con altri indirizzi.
// Funzionano su Flutter web (dall'albero di accessibilità) e sulle pagine normali (dal DOM).
(() => {
  if (window.qa) return 'già pronti';
  const FILES = 'http://127.0.0.1:8799/';
  const STEP_TIMEOUT = 8000;
  const RUN_BUDGET = 38000; // javascript_tool si ferma dopo circa 45 secondi
  const POLL = 150;
  const SETTLE = 300; // il tempo di far partire l'animazione dopo un tocco
  const FILL_ATTEMPTS = 4;
  const SCROLL_STEP = 500;
  const HYDRATION_GRACE = 5000; // quanto si aspetta che React si colleghi a una pagina resa dal server
  const FIELD_GRACE = 1000; // quanto si aspetta un campo prima di cercarlo dal suo valore
  const TAPPABLE = 'button,a,summary,label,input,select,[role=button],[role=tab],[role=menuitem],[role=option],[role=checkbox],[role=radio],[role=switch]';

  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  /** Aspetta che l'app abbia ridisegnato: con il pannello nascosto i fotogrammi sono circa 3 al secondo, non 60. */
  const frames = async count => { for (let i = 0; i < count; i++) await Promise.race([new Promise(requestAnimationFrame), wait(1000)]); };
  // Gli importi formattati usano spazi non separabili: per il confronto valgono come spazi normali.
  const clean = value => String(value ?? '').replace(/\s+/g, ' ').trim();
  const isFlutter = () => !!document.querySelector('flt-semantics-placeholder, flt-semantics, flutter-view');
  const isField = node => /^(INPUT|TEXTAREA|SELECT)$/.test(node.tagName);
  const visible = node => { const box = node.getBoundingClientRect(); return box.width > 0 && box.height > 0; };
  const label = node => clean((node.getAttribute('aria-label') || '') + ' ' + (isField(node) ? '' : node.textContent));

  /** Il testo proprio di un nodo di Flutter, senza quello dei nodi che contiene. */
  const ownLabel = node => clean((node.getAttribute('aria-label') || '') + ' ' + [...node.childNodes]
    .filter(child => !/^FLT-SEMANTICS/.test(child.nodeName)).map(child => child.textContent).join(' '));

  // Il selettore di file del sistema non si può usare: si tiene da parte il campo che l'app voleva aprire.
  let pendingInput = null;
  const nativeClick = HTMLInputElement.prototype.click;
  HTMLInputElement.prototype.click = function () {
    if (this.type !== 'file') return nativeClick.call(this);
    pendingInput = this;
  };

  function semantics() {
    document.querySelector('flt-semantics-placeholder')?.click();
    return document.querySelectorAll('flt-semantics').length;
  }

  function rows() {
    if (isFlutter()) semantics();
    const fields = [...document.querySelectorAll('input,textarea,select')].filter(visible).map(f => clean(f.value));
    const texts = isFlutter()
      ? [...document.querySelectorAll('flt-semantics')].filter(visible).map(ownLabel)
      : document.body.innerText.split('\n').map(clean);
    return [...new Set([...texts, ...fields])].filter(Boolean);
  }

  const matches = (text, wanted) => (wanted instanceof RegExp ? wanted.test(text) : text.includes(clean(wanted)));

  /** Il nodo da toccare: prima il testo identico, poi quello che lo contiene; tra i pari, il più corto. */
  function findTap(wanted, index = 0) {
    const flutter = isFlutter();
    if (flutter) semantics();
    const all = [...document.querySelectorAll(flutter ? 'flt-semantics' : TAPPABLE)].filter(n => visible(n) && matches(label(n) || n.value || '', wanted));
    const tappable = flutter
      ? all.filter(n => /button|checkbox|radio|tab|menuitem|switch|link/.test(n.getAttribute('role') || '') || n.hasAttribute('flt-tappable'))
      : all;
    const exact = tappable.filter(n => !(wanted instanceof RegExp) && label(n) === clean(wanted));
    const nodes = (exact.length ? exact : tappable.length ? tappable : all).sort((a, b) => label(a).length - label(b).length);
    return nodes[index];
  }

  /** Con il pannello nascosto la pagina non ha il focus e il browser non manda gli eventi: Flutter non si accorge del campo. */
  function focusField(field, focused) {
    if (focused) field.focus(); else field.blur();
    if (!document.hasFocus()) field.dispatchEvent(new FocusEvent(focused ? 'focus' : 'blur'));
  }

  /** Su Flutter un campo già compilato non ha etichetta e mostra il suo valore solo con il focus: si guardano uno per uno. */
  async function findByFocus(wanted) {
    if (!isFlutter() || typeof wanted === 'number') return null;
    for (const field of visibleFields().filter(f => !clean(f.getAttribute('aria-label')) && !f.value)) {
      focusField(field, true);
      await frames(3);
      if (clean(field.value) === clean(wanted)) return field;
    }
    return null;
  }

  /**
   * Next.js mostra pulsanti e campi prima che React li colleghi: un tocco in quel momento va perso, un testo si cancella.
   * ponytail: riconosce solo React con Next.js; per altri framework si aggiunge qui il loro segno.
   */
  const servedByNext = () => !!(window.__next_f || document.getElementById('__NEXT_DATA__'));
  const isLive = node => !servedByNext() || Object.keys(node).some(key => key.startsWith('__reactFiber$'));

  /** Il nodo trovato, quando risponde davvero; se React non lo gestisce, dopo un po' lo si usa com'è. */
  const untilLive = async find => await until(() => { const node = find(); return node && isLive(node) && node; }, HYDRATION_GRACE) || find();

  const isDisabled = node => !!node.disabled || node.getAttribute('aria-disabled') === 'true';

  // Un campo compilato può perdere l'etichetta: si ritrova dall'ultimo testo scritto con lo stesso nome.
  const lastWritten = new Map();
  const visibleFields = () => [...document.querySelectorAll('input,textarea')].filter(f => visible(f) && f.type !== 'file');

  function findField(wanted) {
    if (isFlutter()) semantics(); // senza, su Flutter i campi non esistono ancora nella pagina
    const fields = visibleFields();
    if (typeof wanted === 'number') return fields[wanted];
    const name = field => clean([field.getAttribute('aria-label'), field.placeholder, field.name,
      ...[...(field.labels || [])].map(l => l.textContent)].join(' '));
    const written = lastWritten.get(String(wanted));
    return fields.find(f => name(f) === clean(wanted)) || fields.find(f => matches(name(f), wanted))
      || fields.find(f => clean(f.value) === clean(wanted)) || (written && fields.find(f => clean(f.value) === written));
  }

  /** I campi sullo schermo con il loro numero, per scrivere in uno che non ha un'etichetta. */
  const describeFields = () => visibleFields().map((f, i) => `${i} «${clean(f.getAttribute('aria-label') || f.placeholder || f.value)}»`).join(', ') || 'nessuno';

  /** Tocca un punto della pagina, per le icone senza nome. */
  async function touchPoint(x, y) {
    if (isFlutter()) { // l'albero va acceso prima: accenderlo a tocco iniziato sposta il tocco
      semantics();
      await frames(2);
    }
    const target = document.elementFromPoint(x, y);
    if (!target) throw new Error(`il punto ${x},${y} è fuori dalla finestra (${innerWidth}×${innerHeight})`);
    if (isFlutter()) {
      const event = { bubbles: true, composed: true, cancelable: true, clientX: x, clientY: y, pointerId: 1, pointerType: 'mouse', isPrimary: true, button: 0 };
      target.dispatchEvent(new PointerEvent('pointerdown', { ...event, buttons: 1 }));
      target.dispatchEvent(new PointerEvent('pointerup', { ...event, buttons: 0 }));
    }
    target.click();
  }

  async function scrollPage(deltaY) {
    if (isFlutter()) {
      const [clientX, clientY] = [innerWidth / 2, innerHeight / 2];
      document.elementFromPoint(clientX, clientY).dispatchEvent(new WheelEvent('wheel', { bubbles: true, composed: true, cancelable: true, clientX, clientY, deltaY }));
    } else window.scrollBy(0, deltaY);
    await wait(SETTLE);
    await frames(2);
  }

  /** La riga sullo schermo che somiglia di più al testo che manca: di solito è il valore diverso dall'atteso. */
  function nearest(wanted) {
    const words = clean(wanted instanceof RegExp ? wanted.source : wanted).toLowerCase().split(' ').filter(w => w.length > 2);
    const score = row => words.filter(w => row.toLowerCase().includes(w)).length / Math.sqrt(1 + row.length / 80);
    const best = rows().map(row => [score(row), row]).sort((a, b) => b[0] - a[0])[0];
    return best && best[0] > 0 ? best[1].slice(0, 160) : 'niente di simile';
  }

  const onScreen = wanted => { const all = rows(); return all.some(row => matches(row, wanted)) || matches(all.join(' '), wanted); };
  const show = wanted => (wanted instanceof RegExp ? String(wanted) : `«${wanted}»`);
  const list = value => (Array.isArray(value) ? value : [value]);

  async function until(check, timeout) {
    for (const end = Date.now() + timeout; ;) {
      const result = check();
      if (result) return result;
      if (Date.now() > end) return null;
      await wait(POLL);
    }
  }

  async function expectState(wanted, { timeout }, disabled) {
    const inState = () => { const node = findTap(wanted); return node && isDisabled(node) === disabled; };
    if (await until(inState, timeout)) return;
    if (!findTap(wanted)) throw new Error(`non trovo ${show(wanted)}`);
    throw new Error(`${show(wanted)} doveva essere ${disabled ? 'spento, invece è attivo' : 'attivo, invece è spento'}`);
  }

  const ACTIONS = {
    async tap(wanted, { timeout, index }) {
      const found = await until(() => findTap(wanted, index), timeout);
      if (!found) throw new Error(`non trovo da toccare ${show(wanted)} · vicino: «${nearest(wanted)}»`);
      const node = await untilLive(() => findTap(wanted, index)) || found;
      if (isDisabled(node)) throw new Error(`${show(wanted)} c'è ma è spento`);
      const touched = label(node);
      if (!isFlutter()) node.scrollIntoView({ block: 'center' });
      node.click();
      await wait(SETTLE);
      await frames(1);
      return touched === clean(wanted) ? null : `toccato «${touched.slice(0, 60)}»`;
    },
    async fill(wanted, { timeout, text }) {
      const find = () => findField(wanted);
      const found = await until(find, Math.min(FIELD_GRACE, timeout)) || await findByFocus(wanted) || await until(find, timeout);
      if (!found) throw new Error(`non trovo il campo ${show(wanted)} · campi: ${describeFields()}`);
      const field = await untilLive(find) || found;
      focusField(field, true);
      await frames(3);
      const target = document.activeElement && isField(document.activeElement) ? document.activeElement : field;
      const prototype = target.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      const setValue = Object.getOwnPropertyDescriptor(prototype, 'value').set; // così anche React vede il cambio
      // Se Flutter collega il campo dopo che ci si è scritto, rimette il valore di prima: si riscrive.
      for (let attempt = 0; attempt < FILL_ATTEMPTS && (attempt === 0 || target.value !== text); attempt++) {
        setValue.call(target, text);
        // i campi email, numero e data non hanno il cursore: lì setSelectionRange è un errore
        if (target.selectionStart !== null) target.setSelectionRange?.(text.length, text.length);
        for (const name of ['input', 'change']) target.dispatchEvent(new Event(name, { bubbles: true }));
        await frames(3);
      }
      // Su Flutter il focus resta: toglierlo da qui non avvisa l'app, che poi ignora chi riscrive nello stesso campo.
      if (!isFlutter()) focusField(target, false);
      await frames(2);
      if (clean(target.value) !== clean(text)) throw new Error(`il campo ${show(wanted)} ora vale «${target.value}», non «${text}»`);
      lastWritten.set(String(wanted), clean(text));
    },
    async point([x, y]) {
      await touchPoint(x, y);
      await wait(SETTLE);
      await frames(1);
    },
    /** Un numero scorre di quei pixel (negativo: in su); un testo scorre in giù finché compare. */
    async scroll(target, { timeout }) {
      if (typeof target === 'number') return scrollPage(target);
      for (const end = Date.now() + timeout; !onScreen(target);) {
        if (Date.now() > end) throw new Error(`scorrendo in giù non compare ${show(target)} · vicino: «${nearest(target)}»`);
        await scrollPage(SCROLL_STEP);
      }
    },
    async files(paths) {
      if (!(await until(() => pendingInput, STEP_TIMEOUT))) throw new Error('nessun campo file in attesa: prima tocca il pulsante che sceglie il file');
      return setFiles(list(paths));
    },
    async expect(texts, { timeout }) {
      await until(() => list(texts).every(onScreen), timeout);
      const missing = list(texts).filter(wanted => !onScreen(wanted));
      if (missing.length) throw new Error(missing.map(w => `manca ${show(w)} · vicino: «${nearest(w)}»`).join(' | '));
    },
    async absent(texts) {
      const present = list(texts).filter(onScreen);
      if (present.length) throw new Error(`non doveva esserci ${present.map(show).join(', ')}`);
    },
    disabled: (wanted, options) => expectState(wanted, options, true),
    enabled: (wanted, options) => expectState(wanted, options, false),
    async read(pattern) {
      return rows().filter(row => matches(row, pattern)).map(row => row.slice(0, 200)).slice(0, 12);
    },
    async wait(ms) { await wait(ms); },
  };

  async function setFiles(paths) {
    if (!pendingInput) return 'nessun campo file in attesa: tocca prima il pulsante che sceglie il file';
    const transfer = new DataTransfer();
    for (const path of paths) {
      const response = await fetch(FILES + path.split('/').map(encodeURIComponent).join('/'));
      if (!response.ok) throw new Error(`HTTP ${response.status} ${path}`);
      const blob = await response.blob();
      transfer.items.add(new File([blob], path.split('/').pop(), { type: blob.type, lastModified: Date.now() }));
    }
    pendingInput.files = transfer.files;
    for (const name of ['input', 'change']) pendingInput.dispatchEvent(new Event(name, { bubbles: true }));
    pendingInput = null;
    return `${transfer.files.length} file`;
  }

  /**
   * Esegue un copione: un'azione per voce, nell'ordine. Aspetta da solo che le cose compaiano.
   * Si ferma con un errore al primo passo che non torna, così un browser_batch non prosegue su uno stato sbagliato.
   */
  async function run(script) {
    const end = Date.now() + RUN_BUDGET, notes = [];
    for (const [position, step] of script.entries()) {
      const kind = Object.keys(ACTIONS).find(name => name in step);
      const where = `voce ${position + 1} di ${script.length}`;
      if (!kind) throw new Error(`${where}: azione sconosciuta ${JSON.stringify(step)}`);
      if (Date.now() > end) throw new Error(`${where}: tempo finito, rilancia il copione da qui`);
      const timeout = Math.min(step.timeout ?? STEP_TIMEOUT, Math.max(POLL, end - Date.now()));
      try {
        const note = await ACTIONS[kind](step[kind], { ...step, timeout });
        if (note?.length) notes.push(`${position + 1}: ${Array.isArray(note) ? note.join(' ¦ ') : note}`);
      } catch (error) {
        throw new Error(`${where} (${kind}): ${error.message}${notes.length ? ` — prima: ${notes.join('; ')}` : ''}`);
      }
    }
    return [`ok ${script.length} voci`, ...notes].join('\n');
  }

  /** Per lo strumento file_upload (pagine https): mette il campo nella pagina, così «find type="file"» lo trova. */
  function exposeInput() {
    if (!pendingInput) return 'nessun campo file in attesa';
    if (!pendingInput.isConnected) document.body.append(pendingInput);
    return `ok ${pendingInput.accept || 'qualsiasi file'}${pendingInput.multiple ? ', più file' : ''}`;
  }

  window.qa = { run, rows, semantics, setFiles, exposeInput, wait };
  return 'ok';
})();
