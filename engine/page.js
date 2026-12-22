{
  const CONTENTS = JSON.parse(document.getElementById('connections').textContent);
  const { functions: FUNCTIONS, versions: VERSIONS, flows: FLOWS, files: FILES, boxes: BOXES, defaultFile: DEFAULT_FILE } = CONTENTS;
  const LINKS = CONTENTS.links.map(([sourceId, destinationId, kind, line], id) => ({ id, sourceId, destinationId, kind, line }));
  const LINK_LABELS = {
    press: 'ボタン操作', event: 'イベント', request: 'HTTPリクエスト', navigate: '画面遷移',
    impl: '実装', notify: 'コールバック', register: 'コールバック登録',
  };
  const MARK_LABELS = { added: '追加', changed: '変更', removed: '削除' };
  const DASHED_KINDS = new Set(['impl', 'notify', 'register']);
  const MAX_MATCH_COUNT = 24;
  // ブラウザが1つのタブに残す履歴は50件ほど。上限を超えて戻ると別のページへ抜けるので、余裕を持たせる。
  const MAX_VISIT_COUNT = 30;

  const MOTION_MS = 440;
  const LEAVE_MS = 160;
  const ENTER_MS = 220;
  const ENTER_DELAY_MS = 200;
  const DETAIL_SELECTOR = '.summary, .line-number';
  // calculateEase と同じ曲線。スクロールと要素の動きをそろえる。
  const EASING = 'cubic-bezier(.3333,0,.6667,1)';
  const HINT_DELAY_MS = 500;
  const HINT_GAP_PX = 4;
  const HINT_MARGIN_PX = 12;
  const MIN_ANCHOR_TOP_PX = 210;
  const MAX_ANCHOR_RATIO = 0.45;
  const REDUCED_MOTION = matchMedia('(prefers-reduced-motion: reduce)');

  const state = {
    filePath: '', selectedId: null, flowId: FLOWS[0]?.id, isPropertyVisible: false,
    versionIndex: null, functionIds: new Set(), linkIds: new Set(), functionMarks: new Map(), linkMarks: new Map(),
    drawnLinks: [], motionId: 0,
    visit: { index: 0, firstIndex: 0, lastIndex: 0 }, shouldKeepScroll: false,
    hintedButton: null, hintTimer: 0,
  };

  // 読み取り
  const getElement = id => document.getElementById(id);
  const map = getElement('map');
  const mapScroll = getElement('map-scroll');
  // 同じ名前のファイルが多いプロジェクトでは、区別できるところまでフォルダも付ける。
  const getFileName = path => FILES[path].label;
  const getFolder = path => path.slice(0, path.length - getFileName(path).length);
  const getStem = path => path.split('/').pop().replace(/\.\w+$/, '');
  const getQualifiedName = ({ owner, name }) => (owner ? `${owner}.${name}` : name);
  const getColumn = element => element.closest('.column').dataset.column;
  const escapeHtml = text => text.replace(/[&<>"]/g, mark => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[mark]);
  const calculateEase = ratio => ratio * ratio * (3 - 2 * ratio);
  const isInFile = id => FUNCTIONS[id].file === state.filePath;
  const PROPERTY_ONLY_PATHS = new Set(FUNCTIONS.map(({ file }) => file));
  FUNCTIONS.filter(({ kind }) => kind !== 'property').forEach(({ file }) => PROPERTY_ONLY_PATHS.delete(file));

  function isVisible(id) {
    if (!state.functionIds.has(id)) return false;
    const { kind, file } = FUNCTIONS[id];
    return kind !== 'property' || state.isPropertyVisible || state.functionMarks.has(id) || PROPERTY_ONLY_PATHS.has(file);
  }

  const findVisibleIds = () => FUNCTIONS.map((_, id) => id).filter(isVisible);
  const findFilePaths = () => [...new Set([...state.functionIds].map(id => FUNCTIONS[id].file))].sort();
  const findFilePath = route => findFilePaths().find(path => FILES[path].route === route);
  const findVisibleLinks = () =>
    LINKS.filter(({ id, sourceId, destinationId }) => state.linkIds.has(id) && isVisible(sourceId) && isVisible(destinationId));

  function groupBy(entries, getKey) {
    const groups = new Map();
    for (const entry of entries) {
      const key = getKey(entry);
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(entry);
    }
    return [...groups];
  }

  function findMatches(query) {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    if (!words.length) return [];
    return [...state.functionIds].filter(id => {
      const { file, summary } = FUNCTIONS[id];
      const text = `${getQualifiedName(FUNCTIONS[id])} ${file} ${summary}`.toLowerCase();
      return words.every(word => text.includes(word));
    });
  }

  // 版
  function buildTimeText(isoTime) {
    const time = new Date(isoTime);
    const minutes = String(time.getMinutes()).padStart(2, '0');
    return `${time.getFullYear()}年${time.getMonth() + 1}月${time.getDate()}日 ${time.getHours()}:${minutes}`;
  }

  const buildVersionName = ({ commit }) => (commit ? `<code>${escapeHtml(commit)}</code>` : '<span>未コミット</span>');

  function buildCountText(changes) {
    if (!changes) return VERSIONS.length > 1 ? '比較の起点' : '';
    const counts = Object.entries(MARK_LABELS).filter(([mark]) => changes[mark].length)
      .map(([mark, label]) => `${label} ${changes[mark].length}`);
    if (counts.length) return counts.join('・');
    return changes.addedLinks.length + changes.removedLinks.length ? 'つながりだけ変更' : '関数の変更なし';
  }

  /** 最新の状態から、新しい版の変更を順に取り消して、その版の時点の図に戻す。 */
  function restoreVersion(versionIndex) {
    const functionIds = new Set(CONTENTS.currentFunctions);
    const linkIds = new Set(CONTENTS.currentLinks);
    for (let index = VERSIONS.length - 1; index > versionIndex; index--) {
      const { changes } = VERSIONS[index];
      changes.added.forEach(id => functionIds.delete(id));
      changes.removed.forEach(id => functionIds.add(id));
      changes.addedLinks.forEach(id => linkIds.delete(id));
      changes.removedLinks.forEach(id => linkIds.add(id));
    }
    return { functionIds, linkIds };
  }

  function updateVersion(versionIndex) {
    const { functionIds, linkIds } = restoreVersion(versionIndex ?? VERSIONS.length - 1);
    const changes = VERSIONS[versionIndex]?.changes;
    const functionMarks = new Map();
    const linkMarks = new Map();
    if (changes) {
      Object.keys(MARK_LABELS).forEach(mark => changes[mark].forEach(id => functionMarks.set(id, mark)));
      changes.addedLinks.forEach(id => linkMarks.set(id, 'added'));
      changes.removedLinks.forEach(id => linkMarks.set(id, 'removed'));
      changes.removed.forEach(id => functionIds.add(id));
      changes.removedLinks.forEach(id => linkIds.add(id));
    }
    Object.assign(state, { versionIndex, functionIds, linkIds, functionMarks, linkMarks });
  }

  // 組み立て
  /** 長い関数名を、単語の途中ではなく区切りで折り返す。 */
  const buildWrappableText = text =>
    escapeHtml(text).replace(/([:(.])(?=.)/g, '$1<wbr>').replace(/([a-z])([A-Z])/g, '$1<wbr>$2');
  const buildTag = kind => (LINK_LABELS[kind] ? `<span class="tag">${LINK_LABELS[kind]}</span>` : '');

  function buildFunctionName(id, hiddenOwner) {
    const { owner, name } = FUNCTIONS[id];
    const prefix = owner && owner !== hiddenOwner ? `<i>${buildWrappableText(owner)}.</i>` : '';
    return `<span class="name">${prefix}${buildWrappableText(name)}</span>`;
  }

  function buildMarkTag(mark) {
    return mark ? `<span class="tag mark">${MARK_LABELS[mark]}</span>` : '';
  }

  function buildMapButton(id, { hiddenOwner, kinds = [], hasSummary = false, isRepeated = false } = {}) {
    const { summary, line } = FUNCTIONS[id];
    const isSelected = id === state.selectedId;
    const classNames = ['function', isRepeated ? 'again' : '', state.functionMarks.get(id) ?? ''].join(' ');
    // 過去の版では行がずれているので、最新の図でだけ行番号を出す。
    const lineNumber = isSelected && state.versionIndex === null ? `<span class="line-number">${line}行目</span>` : '';
    return `<button class="${classNames}" data-map-id="${id}" ${isRepeated ? '' : `data-key="function:${id}"`} aria-pressed="${isSelected}">
      ${lineNumber}${buildFunctionName(id, hiddenOwner)}${kinds.map(buildTag).join('')}${buildMarkTag(state.functionMarks.get(id))}
      ${hasSummary && summary ? `<span class="summary">${escapeHtml(summary)}</span>` : ''}</button>`;
  }

  function buildSideColumn(column, title, connections) {
    if (!connections.length) return `<div class="column side" data-column="${column}"></div>`;
    const hasSummary = state.selectedId !== null;
    const cards = groupBy(connections, ({ id }) => FUNCTIONS[id].file).map(([path, group]) => {
      const isSameFile = path === state.filePath;
      const hiddenOwner = isSameFile ? FUNCTIONS[state.selectedId].owner : getStem(path);
      const cardKey = isSameFile ? `same-${column}` : path;
      const buttons = groupBy(group, ({ id }) => id).map(([id, links]) =>
        buildMapButton(id, {
          hiddenOwner, hasSummary, kinds: [...new Set(links.map(({ kind }) => kind))],
        }));
      return `<div class="card"><span class="frame" data-key="card:${cardKey}"></span>
        <button class="file" data-key="file:${cardKey}" data-file-path="${path}">${isSameFile ? '同じファイル' : getFileName(path)}</button>${buttons.join('')}</div>`;
    });
    return `<div class="column side" data-column="${column}"><h4>${title}</h4>${cards.join('')}</div>`;
  }

  /** ファイルの中のつながりを、呼び出し元が左、呼び出し先がその右下になる木にする。 */
  function buildFileTree(ids, links) {
    const calleeIds = new Map(groupBy(links, ({ sourceId }) => sourceId)
      .map(([sourceId, group]) => [sourceId, group.sort((a, b) => a.line - b.line).map(({ destinationId }) => destinationId)]));
    const calledIds = new Set(links.map(({ destinationId }) => destinationId));
    const shownIds = new Set();

    function buildBranch(id, hiddenOwner) {
      const isRepeated = shownIds.has(id);
      shownIds.add(id);
      const branches = isRepeated ? [] : (calleeIds.get(id) ?? []).map(calleeId => buildBranch(calleeId, hiddenOwner));
      return `<li>${buildMapButton(id, { hiddenOwner, isRepeated })}${branches.length ? `<ul>${branches.join('')}</ul>` : ''}</li>`;
    }

    const rootIds = ids.filter(id => !calledIds.has(id));
    const owners = groupBy(rootIds, id => FUNCTIONS[id].owner);
    const hasSingleOwner = owners.length === 1 && owners[0][0] === getStem(state.filePath);
    const trees = owners.map(([owner, group]) => {
      const heading = hasSingleOwner ? '' : `<div class="type" data-key="type:${state.filePath}:${owner}">${escapeHtml(owner || 'トップレベル')}</div>`;
      return `${heading}<ul class="tree map-tree">${group.map(id => buildBranch(id, owner)).join('')}</ul>`;
    });
    // 互いに呼び合うだけの関数には根がないので、残りから順に加える。
    const loops = ids.map(id => (shownIds.has(id) ? '' : buildBranch(id, FUNCTIONS[id].owner))).join('');
    return trees.join('') + (loops ? `<ul class="tree map-tree">${loops}</ul>` : '');
  }

  function buildCenterColumn(links) {
    const { filePath, selectedId } = state;
    const { summary } = FILES[filePath];
    const ids = findVisibleIds().filter(isInFile).sort((a, b) => FUNCTIONS[a].line - FUNCTIONS[b].line);
    const isInternal = ({ sourceId, destinationId }) => isInFile(sourceId) && isInFile(destinationId);
    let functions;
    if (selectedId === null) {
      functions = buildFileTree(ids, links.filter(isInternal));
    } else {
      const { owner } = FUNCTIONS[selectedId];
      const movedIds = new Set(links.flatMap(({ sourceId, destinationId }) => [sourceId, destinationId]));
      const others = ids.filter(id => id !== selectedId && !movedIds.has(id)).map(id => buildMapButton(id, { hiddenOwner: owner }));
      functions = buildMapButton(selectedId, { hasSummary: true, hiddenOwner: owner === getStem(filePath) ? owner : undefined })
        + (others.length ? `<div class="others">${others.join('')}</div>` : '');
    }
    const heading = selectedId === null
      ? `<div class="file" data-key="file:${filePath}">${getFileName(filePath)}</div>`
      : `<button class="file" data-key="file:${filePath}" data-file-path="${filePath}" title="ファイル全体を表示">${getFileName(filePath)}</button>`;
    return `<div class="column center" data-column="center"><h4>${getFolder(filePath)}</h4><div class="card">
      <span class="frame" data-key="card:${filePath}"></span>${heading}
      <p class="note file-summary" data-key="summary:${filePath}">${escapeHtml(summary)}</p>${functions}</div></div>`;
  }

  function buildStepTree(steps) {
    let html = '';
    steps.forEach((step, index) => {
      const { owner, file } = FUNCTIONS[step.id];
      const nextDepth = steps[index + 1]?.depth ?? 0;
      const path = owner === getStem(file) ? '' : `<span class="path">${getFileName(file)}</span>`;
      html += `<li class="${DASHED_KINDS.has(step.kind) ? 'dashed' : ''}"><div class="step ${state.functionIds.has(step.id) ? '' : 'absent'}">
        <button class="function ${state.functionMarks.get(step.id) ?? ''}" data-function-id="${step.id}">${buildFunctionName(step.id)}</button>
        ${buildMarkTag(state.functionMarks.get(step.id))}${buildTag(step.kind)}<span>${escapeHtml(step.caption)}</span>${path}</div>`;
      html += nextDepth > step.depth ? '<ul>' : '</li>' + '</ul></li>'.repeat(step.depth - nextDepth);
    });
    return html;
  }

  function buildLinkPath(sourceBox, destinationBox) {
    const startY = sourceBox.top + sourceBox.height / 2;
    const endY = destinationBox.top + destinationBox.height / 2;
    const middleX = (sourceBox.right + destinationBox.left) / 2;
    return `M${sourceBox.right} ${startY}C${middleX} ${startY} ${middleX} ${endY} ${destinationBox.left} ${endY}`;
  }

  // 動き
  function measureBox(element, origin) {
    const { left, right, top, width, height } = element.getBoundingClientRect();
    return { left: left - origin.left, right: right - origin.left, top: top - origin.top, width, height };
  }

  /** 図を描き直す前に、どの要素がどこにあったかを控える。 */
  function measureMap() {
    const origin = map.getBoundingClientRect();
    const placements = [...map.querySelectorAll('.column [data-key]')].map(element => {
      const { backgroundColor, color } = getComputedStyle(element);
      const detailNames = [...element.querySelectorAll(DETAIL_SELECTOR)].map(({ className }) => className);
      return { element, key: element.dataset.key, column: getColumn(element), box: measureBox(element, origin), backgroundColor, color, detailNames };
    });
    return { placements, svg: map.querySelector(':scope > svg'), isOnScreen: origin.top < innerHeight && origin.bottom > 0 };
  }

  function animateLeaving(element, box) {
    const copy = element.cloneNode(true);
    copy.classList.add('leaving');
    copy.removeAttribute('data-key');
    copy.inert = true;
    if (box) Object.assign(copy.style, { left: `${box.left}px`, top: `${box.top}px`, width: `${box.width}px`, height: `${box.height}px` });
    map.append(copy);
    copy.animate([{ opacity: getComputedStyle(copy).opacity }, { opacity: 0 }], { duration: LEAVE_MS, fill: 'forwards' })
      .finished.finally(() => copy.remove());
  }

  function animateEntering(element) {
    element.animate([{ opacity: 0 }, { opacity: 1 }], { duration: ENTER_MS, delay: ENTER_DELAY_MS, fill: 'backwards' });
  }

  function animateMove(element, previous, box) {
    const isFrame = element.classList.contains('frame');
    const start = { transform: `translate(${previous.box.left - box.left}px,${previous.box.top - box.top}px)` };
    const end = { transform: 'none' };
    if (isFrame) {
      Object.assign(start, { width: `${previous.box.width}px`, height: `${previous.box.height}px` });
      Object.assign(end, { width: `${box.width}px`, height: `${box.height}px` });
    } else {
      // 色は先に変え終える。移動と同じ長さで変えると、地と文字が同じ灰色になって読めない時間ができる。
      const { backgroundColor, color } = getComputedStyle(element);
      element.animate([{ backgroundColor: previous.backgroundColor, color: previous.color }, { backgroundColor, color }], { duration: LEAVE_MS });
      for (const detail of element.querySelectorAll(DETAIL_SELECTOR)) {
        if (!previous.detailNames.includes(detail.className)) animateEntering(detail);
      }
    }
    element.animate([start, end], { duration: MOTION_MS, easing: EASING });
  }

  /** 前後の両方にある要素は前の場所から動かし、なくなる要素は消し、増えた要素は後から出す。 */
  function animateMap({ placements, svg }) {
    const origin = map.getBoundingClientRect();
    const placementsByKey = new Map(groupBy(placements, ({ key }) => key));
    const movedPlacements = new Set();
    for (const element of map.querySelectorAll('.column [data-key]')) {
      const candidates = placementsByKey.get(element.dataset.key) ?? [];
      const column = getColumn(element);
      const previous = candidates.find(candidate => candidate.column === column) ?? candidates[0];
      if (previous) {
        movedPlacements.add(previous);
        animateMove(element, previous, measureBox(element, origin));
      } else {
        animateEntering(element);
      }
    }
    placements.filter(placement => !movedPlacements.has(placement)).forEach(({ element, box }) => animateLeaving(element, box));
    if (svg) {
      const remainingIds = new Set(state.drawnLinks.map(({ id }) => String(id)));
      svg.querySelector('defs').remove();
      svg.querySelectorAll('.link').forEach(path => { if (remainingIds.has(path.dataset.linkId)) path.remove(); });
      animateLeaving(svg);
    }
  }

  /** 要素が動いている間、線を付いて行かせながら、選んだ関数が見える位置までスクロールする。 */
  function followMotion(destinationTop, onFinish) {
    const motionId = ++state.motionId;
    const sourceTop = scrollY;
    const beganAt = performance.now();
    let isScrollInterrupted = false;
    const interruptScroll = () => { isScrollInterrupted = true; };
    const interruptions = ['wheel', 'touchstart', 'keydown'];
    interruptions.forEach(name => addEventListener(name, interruptScroll, { passive: true, once: true }));

    function finish() {
      interruptions.forEach(name => removeEventListener(name, interruptScroll));
      if (motionId === state.motionId) onFinish();
    }

    function advance(now) {
      if (motionId !== state.motionId) return finish();
      const ratio = Math.min(1, Math.max(0, (now - beganAt) / MOTION_MS));
      if (!isScrollInterrupted) scrollTo({ top: sourceTop + (destinationTop - sourceTop) * calculateEase(ratio), behavior: 'instant' });
      drawLinks();
      if (ratio < 1) requestAnimationFrame(advance);
      else finish();
    }
    requestAnimationFrame(advance);
  }

  /** 押した関数がなるべく同じ高さに残るスクロール位置。 */
  function findScrollTop(clickedTop) {
    const anchor = map.querySelector('.center [aria-pressed=true]') ?? map.querySelector('.center .file');
    const { top } = anchor.getBoundingClientRect();
    const anchorTop = Math.max(MIN_ANCHOR_TOP_PX, Math.min(clickedTop ?? top, innerHeight * MAX_ANCHOR_RATIO));
    const section = getElement('files');
    const sectionHeight = Math.max(innerHeight, mapScroll.offsetTop - section.offsetTop + map.offsetHeight);
    const pageHeight = document.documentElement.scrollHeight - section.offsetHeight + sectionHeight;
    return Math.max(0, Math.min(scrollY + top - anchorTop, pageHeight - innerHeight));
  }

  // 表示
  function drawLinks() {
    const origin = map.getBoundingClientRect();
    for (const { path, source, destination } of state.drawnLinks) {
      path.setAttribute('d', buildLinkPath(measureBox(source, origin), measureBox(destination, origin)));
    }
  }

  function showLinks(links, previousLinkIds) {
    const findButton = (id, column) => map.querySelector(`[data-column="${column}"] [data-key="function:${id}"]`);
    const isFocused = state.selectedId !== null;
    // ファイル全体を表示しているとき、ファイル内のつながりは中央の字下げが示すので、線は引かない。
    const crossingLinks = isFocused ? links : links.filter(({ sourceId, destinationId }) => isInFile(sourceId) !== isInFile(destinationId));
    const drawings = crossingLinks.map(link => {
      const { id, sourceId, destinationId, kind } = link;
      const isCaller = isFocused ? destinationId === state.selectedId : !isInFile(sourceId);
      const isCallee = isFocused ? sourceId === state.selectedId : !isInFile(destinationId);
      const source = findButton(sourceId, isCaller ? 'caller' : 'center');
      const destination = findButton(destinationId, isCallee ? 'callee' : 'center');
      const classNames = ['link', DASHED_KINDS.has(kind) && 'dashed', isFocused && 'active', state.linkMarks.get(id), previousLinkIds.has(id) && 'kept'];
      return { ...link, source, destination, classNames: classNames.filter(Boolean).join(' ') };
    }).filter(({ source, destination }) => source && destination);
    const buildTip = id => `<marker id="${id}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0.5L8 4L0 7.5z"/></marker>`;
    map.insertAdjacentHTML('beforeend', `<svg aria-hidden="true"><defs>${['tip', 'tip-active', 'tip-added'].map(buildTip).join('')}</defs>
      ${drawings.map(({ id, classNames }) => `<path class="${classNames}" data-link-id="${id}"/>`).join('')}</svg>`);
    const paths = map.querySelectorAll(':scope > svg:last-child > path');
    state.drawnLinks = drawings.map((drawing, index) => ({ ...drawing, path: paths[index] }));
    drawLinks();
  }

  function showMapContents() {
    const { selectedId } = state;
    const visibleLinks = findVisibleLinks();
    const isFocused = selectedId !== null;
    const links = visibleLinks.filter(({ sourceId, destinationId }) =>
      isFocused ? sourceId === selectedId || destinationId === selectedId : isInFile(sourceId) || isInFile(destinationId));
    const callers = links
      .filter(({ sourceId, destinationId }) => (isFocused ? destinationId === selectedId : !isInFile(sourceId)))
      .map(({ sourceId, destinationId, kind }) => ({ id: sourceId, kind, order: FUNCTIONS[destinationId].line }));
    const callees = links
      .filter(({ sourceId, destinationId }) => (isFocused ? sourceId === selectedId : !isInFile(destinationId)))
      .map(({ sourceId, destinationId, kind, line }) => ({ id: destinationId, kind, order: isFocused ? line : FUNCTIONS[sourceId].line }));
    const sortByOrder = connections => connections.sort((a, b) => a.order - b.order);
    const previousLinkIds = new Set(state.drawnLinks.map(({ id }) => id));
    map.classList.remove('tracing');
    map.innerHTML = buildSideColumn('caller', '呼び出し元', sortByOrder(callers)) + buildCenterColumn(links)
      + buildSideColumn('callee', '呼び出し先', sortByOrder(callees));
    showLinks(links, previousLinkIds);
    getElement('file-choice').value = state.filePath;
  }

  /** 横幅が足りない画面でも、中央のカードが見えるようにする。 */
  function centerMap(behavior) {
    const centerCard = map.querySelector('.center');
    mapScroll.scrollTo({ left: centerCard.offsetLeft - (mapScroll.clientWidth - centerCard.offsetWidth) / 2, behavior });
  }

  /** @param destinationTop 動かした先のスクロール位置。省くと、選んだ関数が見える位置にする。 */
  function showFile({ clickedTop, destinationTop } = {}) {
    const previousMap = measureMap();
    const focusedKey = map.contains(document.activeElement) ? document.activeElement.dataset.key : null;
    const section = getElement('files');
    section.style.minHeight = `${section.offsetHeight}px`;
    mapScroll.style.minHeight = `${mapScroll.offsetHeight}px`;
    showMapContents();
    if (focusedKey) {
      const refocused = map.querySelector(`.center [data-key="${CSS.escape(focusedKey)}"]`) ?? map.querySelector('.center button');
      refocused?.focus({ preventScroll: true });
    }
    const scrollTop = destinationTop ?? findScrollTop(clickedTop);
    centerMap(REDUCED_MOTION.matches ? 'instant' : 'smooth');
    const release = () => { section.style.minHeight = mapScroll.style.minHeight = ''; };
    if (REDUCED_MOTION.matches) {
      release();
      scrollTo({ top: scrollTop, behavior: 'instant' });
      return;
    }
    if (previousMap.isOnScreen) animateMap(previousMap);
    followMotion(scrollTop, release);
  }

  function showFlow() {
    getElement('flows').hidden = !FLOWS.length;
    if (!FLOWS.length) return;
    const flow = FLOWS.find(({ id }) => id === state.flowId);
    const hasChanges = ({ steps }) => steps.some(({ id }) => state.functionMarks.has(id));
    getElement('flow-tabs').innerHTML = FLOWS.map(entry =>
      `<button data-flow-id="${entry.id}" aria-pressed="${entry === flow}" class="${hasChanges(entry) ? 'has-changes' : ''}">${escapeHtml(entry.title)}</button>`).join('');
    getElement('flow-title').textContent = flow.title;
    getElement('flow-summary').textContent = flow.summary;
    getElement('flow-steps').innerHTML = buildStepTree(flow.steps);
  }

  function changeFlow(flowId) {
    const scroll = getElement('flow-scroll');
    const previousHeight = scroll.offsetHeight;
    state.flowId = flowId;
    showFlow();
    if (REDUCED_MOTION.matches) return;
    scroll.animate([{ height: `${previousHeight}px` }, { height: `${scroll.offsetHeight}px` }], { duration: MOTION_MS, easing: EASING });
    getElement('flow-steps').animate([{ opacity: 0 }, { opacity: 1 }], { duration: ENTER_MS });
  }

  function showFileChoices() {
    const changedPaths = groupBy([...state.functionMarks.keys()], id => FUNCTIONS[id].file);
    const changeCounts = new Map(changedPaths.map(([path, ids]) => [path, ids.length]));
    const buildOption = path =>
      `<option value="${path}">${getFileName(path)}${changeCounts.has(path) ? `（差分 ${changeCounts.get(path)}）` : ''}</option>`;
    getElement('file-choice').innerHTML = groupBy(findFilePaths(), getFolder).map(([folder, paths]) =>
      `<optgroup label="${folder}">${paths.map(buildOption).join('')}</optgroup>`).join('');
  }

  function showOverviewChanges() {
    const changedPaths = new Set([...state.functionMarks.keys()].map(id => FUNCTIONS[id].file));
    document.querySelectorAll('#overview [data-box]').forEach(box =>
      box.classList.toggle('has-changes', BOXES[box.dataset.box].some(path => changedPaths.has(path))));
  }

  /** 指した箱から出る線と、その箱に入る線だけを目立たせる。 */
  function handleOverviewTrace({ target: pointed }) {
    const number = pointed.closest?.('[data-box]')?.dataset.box;
    getElement('overview').classList.toggle('tracing', number !== undefined);
    document.querySelectorAll('#overview .edge').forEach(({ classList, dataset }) =>
      classList.toggle('active', number !== undefined && [dataset.source, dataset.destination].includes(number)));
  }

  /** 版で変わった関数を、ファイルごとに並べる。 */
  function buildVersionChanges({ changes }) {
    const marks = new Map(Object.keys(MARK_LABELS).flatMap(mark => changes[mark].map(id => [id, mark])));
    return groupBy([...marks.keys()], id => FUNCTIONS[id].file).sort(([a], [b]) => a.localeCompare(b)).map(([path, ids]) =>
      `<h4>${getFileName(path)}</h4><ul>${ids.map(id => `<li><button class="function ${marks.get(id)}" data-function-id="${id}">
        ${buildFunctionName(id, getStem(path))}${buildMarkTag(marks.get(id))}</button></li>`).join('')}</ul>`).join('');
  }

  function buildVersionEntry(version, index) {
    const { changes, subject, committedAt } = version;
    return `<li><button class="version" data-version-index="${index}" aria-pressed="false" ${changes ? '' : 'disabled'}>
      ${buildVersionName(version)}<time datetime="${committedAt}">${buildTimeText(committedAt)}</time>
      ${subject ? `<span class="subject">${escapeHtml(subject)}</span>` : ''}
      <span class="counts">${buildCountText(changes)}</span></button>
      ${changes ? `<div class="version-changes"><div>${buildVersionChanges(version)}</div></div>` : ''}</li>`;
  }

  function showVersionList() {
    const latest = VERSIONS.at(-1);
    getElement('version-toggle').innerHTML = `<span>最終更新</span>${buildVersionName(latest)}<time datetime="${latest.committedAt}">${buildTimeText(latest.committedAt)}</time>`;
    getElement('version-list').innerHTML = VERSIONS.map(buildVersionEntry).reverse().join('');
    getElement('version-note').hidden = VERSIONS.length > 1;
  }

  function showVersionChoice() {
    document.querySelectorAll('[data-version-index]').forEach(button =>
      button.setAttribute('aria-pressed', Number(button.dataset.versionIndex) === state.versionIndex));
    const version = VERSIONS[state.versionIndex];
    const status = getElement('version-status');
    status.hidden = !version;
    if (!version) return;
    status.innerHTML = `<span>${buildVersionName(version)} の差分を表示中</span>
      <button popovertarget="version-panel">一覧</button><button data-version-close>閉じる</button>`;
  }

  function changeVersion(versionIndex) {
    updateVersion(versionIndex);
    if (state.selectedId !== null && !isVisible(state.selectedId)) state.selectedId = null;
    if (!findFilePaths().includes(state.filePath)) Object.assign(state, { filePath: findFilePaths()[0], selectedId: null });
    showVersionChoice();
    showOverviewChanges();
    showFlow();
    showFileChoices();
    if (parseRoute() || state.selectedId !== null) history.replaceState(history.state, '', buildRoute());
    showFile({ destinationTop: scrollY });
  }

  function showMatches(query) {
    const matches = findMatches(query);
    const buttons = matches.slice(0, MAX_MATCH_COUNT).map(id =>
      `<button data-function-id="${id}"><code>${buildFunctionName(id)}</code><small>${escapeHtml(FUNCTIONS[id].summary)}</small></button>`);
    if (query.trim() && !matches.length) buttons.push('<p class="note">見つかりませんでした。</p>');
    if (matches.length > MAX_MATCH_COUNT) buttons.push(`<p class="note">ほかに${matches.length - MAX_MATCH_COUNT}件あります。言葉を足すと絞れます。</p>`);
    getElement('matches').innerHTML = buttons.join('');
  }

  // 移動
  function buildRoute() {
    const selection = state.selectedId === null ? '' : `/${encodeURIComponent(getQualifiedName(FUNCTIONS[state.selectedId]))}`;
    return `#${encodeURIComponent(FILES[state.filePath].route)}${selection}`;
  }

  function parseRoute() {
    const [route, name = ''] = location.hash.slice(1).split('/').map(decodeURIComponent);
    const filePath = findFilePath(route);
    if (!filePath) return null;
    const selectedId = FUNCTIONS.findIndex((entry, id) => entry.file === filePath && getQualifiedName(entry) === name && state.functionIds.has(id));
    return { filePath, selectedId: selectedId < 0 ? null : selectedId };
  }

  function selectFile({ filePath, selectedId }) {
    Object.assign(state, { filePath, selectedId });
    if (selectedId === null || isVisible(selectedId)) return;
    state.isPropertyVisible = true;
    getElement('property-visibility').checked = true;
  }

  function showVisitButtons() {
    const { index, firstIndex, lastIndex } = state.visit;
    getElement('visit-back').disabled = index <= firstIndex;
    getElement('visit-forward').disabled = index >= lastIndex;
  }

  /** 新しい場所を履歴に加える。戻ってから別の場所を開くと、その先の履歴は消える。 */
  function addVisit() {
    const index = state.visit.index + 1;
    const firstIndex = Math.max(state.visit.firstIndex, index - MAX_VISIT_COUNT + 1);
    state.visit = { index, firstIndex, lastIndex: index };
  }

  /** 前に見ていた図と位置に戻れるように、履歴へ残す。同じ場所を開き直したときは加えない。 */
  function openFile(filePath, selectedId = null, clickedTop) {
    const isSamePlace = filePath === state.filePath && selectedId === state.selectedId;
    if (!isSamePlace) history.replaceState({ ...state.visit, scrollTop: scrollY }, '');
    selectFile({ filePath, selectedId });
    if (!isSamePlace) {
      addVisit();
      history.pushState(state.visit, '', buildRoute());
      showVisitButtons();
    }
    showFile({ clickedTop });
  }

  const openFunction = (id, clickedTop) => openFile(FUNCTIONS[id].file, id, clickedTop);

  // 操作
  function handleHistory({ state: visit }) {
    // 記録がないのは、URL を書き換えて開いた新しい場所。
    if (visit) state.visit = { ...state.visit, index: visit.index };
    else addVisit();
    history.replaceState({ ...visit, ...state.visit }, '');
    selectFile(parseRoute() ?? { filePath: (findFilePaths().includes(DEFAULT_FILE) ? DEFAULT_FILE : findFilePaths()[0]), selectedId: null });
    showVisitButtons();
    showFile({ destinationTop: state.shouldKeepScroll ? scrollY : visit?.scrollTop });
    state.shouldKeepScroll = false;
  }

  /** 続けて押せるように、ボタンの位置は動かさない。 */
  function handleVisitClick({ currentTarget: button }) {
    state.shouldKeepScroll = true;
    if (button.id === 'visit-back') history.back();
    else history.forward();
  }

  function handleMapClick({ target: clicked }) {
    const button = clicked.closest('[data-file-path], [data-map-id]');
    if (!button) return;
    const { top } = button.getBoundingClientRect();
    if (button.dataset.filePath) return openFile(button.dataset.filePath, null, top);
    const id = Number(button.dataset.mapId);
    openFile(FUNCTIONS[id].file, id === state.selectedId ? null : id, top);
  }

  /** ファイル全体を表示しているとき、指した関数の線だけを目立たせる。 */
  function handleTrace({ target: pointed }) {
    if (state.selectedId !== null) return;
    const button = pointed.closest?.('[data-map-id]');
    const id = button ? Number(button.dataset.mapId) : null;
    map.classList.toggle('tracing', id !== null);
    state.drawnLinks.forEach(({ path, sourceId, destinationId }) => path.classList.toggle('active', id === sourceId || id === destinationId));
  }

  // 説明の吹き出し
  const findHintedButton = element =>
    element.closest?.('#map .column [data-map-id], #map .column [data-file-path], .version-changes [data-function-id]') ?? null;

  /** 説明がすでに見えているものには、吹き出しを出さない。 */
  function buildHintText(button) {
    const { mapId, functionId, filePath } = button.dataset;
    if (filePath) return filePath === state.filePath ? '' : FILES[filePath].summary;
    return button.querySelector('.summary') ? '' : FUNCTIONS[mapId ?? functionId].summary;
  }

  function showHint(button) {
    const text = buildHintText(button);
    if (!text || !button.isConnected) return;
    const hint = getElement('hint');
    hint.textContent = text;
    hint.showPopover();
    const { left } = (button.querySelector('.name') ?? button).getBoundingClientRect();
    const { top, bottom } = button.getBoundingClientRect();
    const isBelow = bottom + HINT_GAP_PX + hint.offsetHeight <= innerHeight - HINT_MARGIN_PX;
    hint.style.left = `${Math.max(HINT_MARGIN_PX, Math.min(left, innerWidth - hint.offsetWidth - HINT_MARGIN_PX))}px`;
    hint.style.top = `${isBelow ? bottom + HINT_GAP_PX : top - HINT_GAP_PX - hint.offsetHeight}px`;
    button.setAttribute('aria-describedby', 'hint');
  }

  function closeHint() {
    clearTimeout(state.hintTimer);
    if (!getElement('hint').matches(':popover-open')) return;
    getElement('hint').hidePopover();
    state.hintedButton?.removeAttribute('aria-describedby');
  }

  function changeHintedButton(button) {
    if (button === state.hintedButton) return;
    closeHint();
    state.hintedButton = button;
    if (button) state.hintTimer = setTimeout(showHint, HINT_DELAY_MS, button);
  }

  function handleFunctionClick({ target: clicked }) {
    const button = clicked.closest('[data-function-id]');
    if (button) openFunction(Number(button.dataset.functionId));
  }

  function closeMatches() {
    getElement('function-search').value = '';
    showMatches('');
  }

  function handleVersionClick(event) {
    const button = event.target.closest('[data-version-index]');
    if (!button) {
      if (event.target.closest('[data-function-id]')) getElement('version-panel').hidePopover();
      return handleFunctionClick(event);
    }
    const index = Number(button.dataset.versionIndex);
    changeVersion(index === state.versionIndex ? null : index);
  }

  getElement('version-panel').addEventListener('click', handleVersionClick);
  getElement('version-status').addEventListener('click', ({ target: clicked }) => {
    if (clicked.closest('[data-version-close]')) changeVersion(null);
  });
  getElement('overview').addEventListener('click', event => {
    const box = event.target.closest('a');
    const filePath = box && findFilePath(decodeURIComponent(box.getAttribute('href').slice(1)));
    if (!filePath) return;
    event.preventDefault();
    openFile(filePath);
  });
  ['pointerover', 'focusin'].forEach(name => getElement('overview').addEventListener(name, handleOverviewTrace));
  getElement('overview').addEventListener('pointerleave', handleOverviewTrace);
  getElement('flow-tabs').addEventListener('click', ({ target: clicked }) => {
    if (clicked.dataset.flowId) changeFlow(clicked.dataset.flowId);
  });
  getElement('flow-steps').addEventListener('click', handleFunctionClick);
  getElement('matches').addEventListener('click', event => {
    handleFunctionClick(event);
    closeMatches();
  });
  getElement('function-search').addEventListener('input', ({ target: field }) => showMatches(field.value));
  getElement('function-search').addEventListener('keydown', ({ key, isComposing }) => {
    if (key === 'Escape') closeMatches();
    if (key === 'Enter' && !isComposing) getElement('matches').querySelector('button')?.click();
  });
  document.addEventListener('pointerdown', ({ target: pressed }) => {
    if (!pressed.closest('.search')) getElement('matches').innerHTML = '';
  });
  getElement('file-choice').addEventListener('change', ({ target: field }) => openFile(field.value));
  getElement('property-visibility').addEventListener('change', ({ target: field }) => {
    state.isPropertyVisible = field.checked;
    if (state.selectedId !== null && !isVisible(state.selectedId)) {
      state.selectedId = null;
      history.replaceState(history.state, '', buildRoute());
    }
    showFile();
  });
  map.addEventListener('click', handleMapClick);
  map.addEventListener('pointerover', handleTrace);
  map.addEventListener('pointerleave', handleTrace);
  getElement('visit-back').addEventListener('click', handleVisitClick);
  getElement('visit-forward').addEventListener('click', handleVisitClick);
  addEventListener('popstate', handleHistory);
  // pointerover は、図が動いて別の関数が下に来ただけでも起きるので、実際に動かしたときだけ見る。
  document.addEventListener('pointermove', ({ target: pointed, pointerType }) => {
    if (pointerType !== 'touch') changeHintedButton(findHintedButton(pointed));
  });
  document.documentElement.addEventListener('pointerleave', () => changeHintedButton(null));
  document.addEventListener('focusin', ({ target: focused }) => {
    if (focused.matches(':focus-visible')) changeHintedButton(findHintedButton(focused));
  });
  ['pointerdown', 'keydown'].forEach(name => document.addEventListener(name, closeHint, { capture: true }));
  addEventListener('scroll', closeHint, { capture: true, passive: true });

  history.scrollRestoration = 'manual';
  // 再読み込みしたときは、記録しておいた位置から続ける。
  if (history.state) {
    const { index, firstIndex, lastIndex } = history.state;
    state.visit = { index, firstIndex, lastIndex };
  } else {
    history.replaceState(state.visit, '');
  }
  getElement('property-choice').hidden = !FUNCTIONS.some(({ kind }) => kind === 'property');
  showVisitButtons();
  updateVersion(null);
  showVersionList();
  showFlow();
  showFileChoices();
  const initialRoute = parseRoute();
  selectFile(initialRoute ?? { filePath: (findFilePaths().includes(DEFAULT_FILE) ? DEFAULT_FILE : findFilePaths()[0]), selectedId: null });
  showMapContents();
  centerMap('instant');
  if (initialRoute) scrollTo({ top: findScrollTop(), behavior: 'instant' });
  new ResizeObserver(drawLinks).observe(map);
}
