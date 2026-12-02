let episodes = [];
let currentIndex = 0;

async function init() {
  try {
    const res = await fetch("episodes.json");
    episodes = await res.json();

    if (!episodes || episodes.length === 0) {
      document.getElementById("ep-title").textContent = "아직 작성된 글이 없습니다.";
      return;
    }

    // URL 쿼리(?ep=숫자) 확인, 없으면 가장 최신 글(마지막 인덱스) 표시
    const params = new URLSearchParams(window.location.search);
    const epParam = parseInt(params.get("ep"), 10);

    const foundIndex = episodes.findIndex((ep) => ep.id === epParam);
    currentIndex = foundIndex !== -1 ? foundIndex : episodes.length - 1;

    renderEpisode(currentIndex);
    renderArchiveList();
    bindEvents();
  } catch (err) {
    document.getElementById("ep-title").textContent = "데이터를 불러오지 못했습니다.";
    console.error(err);
  }
}

function renderEpisode(index) {
  const ep = episodes[index];
  if (!ep) return;

  // 메타데이터 및 본문 렌더링
  document.title = `${ep.title} - FRAGMENTS`;
  document.getElementById("ep-number").textContent = `#${String(ep.id).padStart(3, "0")}`;
  document.getElementById("ep-date").textContent = ep.date;
  document.getElementById("ep-title").textContent = ep.title;
  // [추가] 이미지 렌더링 처리
  const imgWrap = document.getElementById("ep-image-wrap");
  const imgEl = document.getElementById("ep-image");
  if (ep.image) {
    imgEl.src = ep.image;
    imgEl.title = ep.alt || ""; // 이미지에 마우스를 올려도 사족이 뜸
    imgWrap.classList.remove("hidden");
  } else {
    imgEl.src = "";
    imgWrap.classList.add("hidden");
  }

  const contentEl = document.getElementById("ep-content");
  contentEl.textContent = ep.content;
  contentEl.title = ep.alt || ""; // 진짜 xkcd처럼 브라우저 기본 툴팁도 지원

  // 사족 박스 초기화
  const altBox = document.getElementById("alt-box");
  const altHint = document.getElementById("alt-hint");
  if (ep.alt) {
    altBox.textContent = `※ ${ep.alt}`;
    altHint.style.display = "block";
    altBox.classList.add("hidden");
  } else {
    altHint.style.display = "none";
    altBox.classList.add("hidden");
  }

  // 퍼머링크 갱신
  const shareUrl = `${window.location.origin}${window.location.pathname}?ep=${ep.id}`;
  const permalinkEl = document.getElementById("ep-permalink");
  permalinkEl.href = `?ep=${ep.id}`;
  permalinkEl.textContent = shareUrl;

  // 버튼 활성화/비활성화 처리
  const isFirst = index === 0;
  const isLast = index === episodes.length - 1;

  ["top", "bot"].forEach((pos) => {
    document.getElementById(`btn-first-${pos}`).disabled = isFirst;
    document.getElementById(`btn-prev-${pos}`).disabled = isFirst;
    document.getElementById(`btn-next-${pos}`).disabled = isLast;
    document.getElementById(`btn-last-${pos}`).disabled = isLast;
    document.getElementById(`btn-random-${pos}`).disabled = episodes.length <= 1;
  });
}

function navigateTo(index) {
  if (index < 0 || index >= episodes.length) return;
  currentIndex = index;
  const ep = episodes[currentIndex];
  window.history.pushState({}, "", `?ep=${ep.id}`);
  renderEpisode(currentIndex);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function renderArchiveList() {
  const listEl = document.getElementById("archive-list");
  listEl.innerHTML = "";

  // 최신 글이 위로 오도록 역순 렌더링
  [...episodes].reverse().forEach((ep) => {
    const li = document.createElement("li");
    const a = document.createElement("a");
    a.href = `?ep=${ep.id}`;
    a.textContent = `[${ep.date}] ${ep.title}`;
    a.addEventListener("click", (e) => {
      e.preventDefault();
      const idx = episodes.findIndex((item) => item.id === ep.id);
      navigateTo(idx);
    });
    li.appendChild(a);
    listEl.appendChild(li);
  });
}

function bindEvents() {
  ["top", "bot"].forEach((pos) => {
    document.getElementById(`btn-first-${pos}`).addEventListener("click", () => navigateTo(0));
    document.getElementById(`btn-prev-${pos}`).addEventListener("click", () => navigateTo(currentIndex - 1));
    document.getElementById(`btn-next-${pos}`).addEventListener("click", () => navigateTo(currentIndex + 1));
    document.getElementById(`btn-last-${pos}`).addEventListener("click", () => navigateTo(episodes.length - 1));

    document.getElementById(`btn-random-${pos}`).addEventListener("click", () => {
      if (episodes.length <= 1) return;
      let randIndex;
      do {
        randIndex = Math.floor(Math.random() * episodes.length);
      } while (randIndex === currentIndex);
      navigateTo(randIndex);
    });
  });

  // 키보드 좌우 방향키로 이전/다음 글 이동 지원
  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") navigateTo(currentIndex - 1);
    if (e.key === "ArrowRight") navigateTo(currentIndex + 1);
  });

  // 모바일/클릭 사용자를 위한 사족 토글
  document.getElementById("alt-hint").addEventListener("click", () => {
    document.getElementById("alt-box").classList.toggle("hidden");
  });

  // 전체 목록 토글
  document.getElementById("btn-toggle-archive").addEventListener("click", () => {
    document.getElementById("archive-list").classList.toggle("hidden");
  });

  // 브라우저 뒤로가기/앞으로가기 대응
  window.addEventListener("popstate", () => {
    const params = new URLSearchParams(window.location.search);
    const epParam = parseInt(params.get("ep"), 10);
    const foundIndex = episodes.findIndex((ep) => ep.id === epParam);
    currentIndex = foundIndex !== -1 ? foundIndex : episodes.length - 1;
    renderEpisode(currentIndex);
  });
}

init();
