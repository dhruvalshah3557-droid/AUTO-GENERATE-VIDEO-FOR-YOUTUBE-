async function generate(campaign, fmt) {
  const status = document.getElementById("status");
  const buttons = document.querySelectorAll("button");
  buttons.forEach((b) => { b.disabled = true; });
  status.textContent = "Tracking beats and rendering the " + campaign + " film. This can take a minute.";
  try {
    const res = await fetch("/api/generate/" + campaign + "/" + fmt, { method: "POST" });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.error || "Render failed");
    }
    status.textContent = data.cta + " film ready · " + Math.round(data.tempo) + " BPM · " + data.url;
    window.location.reload();
  } catch (err) {
    status.textContent = err.message || "Could not render. Try again.";
    buttons.forEach((b) => { b.disabled = false; });
  }
}

document.querySelectorAll("button[data-campaign]").forEach((button) => {
  button.addEventListener("click", () => generate(button.dataset.campaign, button.dataset.fmt));
});

function node(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text) item.textContent = text;
  return item;
}

function renderGrowth(growth) {
  const grid = document.getElementById("growth-grid");
  if (!grid || !growth) return;
  grid.textContent = "";

  const cadence = node("article", "growth-card");
  cadence.appendChild(node("h4", null, "Posting cadence"));
  const cadenceList = node("ul");
  Object.values(growth.posting_cadence || {}).forEach((value) => {
    cadenceList.appendChild(node("li", null, value));
  });
  cadence.appendChild(cadenceList);
  grid.appendChild(cadence);

  const times = node("article", "growth-card");
  times.appendChild(node("h4", null, "Best posting times"));
  const timeList = node("ul");
  Object.entries(growth.best_times || {}).forEach(([platform, slots]) => {
    timeList.appendChild(node("li", null, platform.replaceAll("_", " ") + ": " + slots.join(", ")));
  });
  times.appendChild(timeList);
  grid.appendChild(times);

  [["Search and SEO", growth.seo_checklist], ["Community", growth.community_rules], ["Compliance", growth.compliance_rules]].forEach(([title, values]) => {
    const card = node("article", "growth-card");
    card.appendChild(node("h4", null, title));
    const list = node("ul");
    (values || []).forEach((value) => list.appendChild(node("li", null, value)));
    card.appendChild(list);
    grid.appendChild(card);
  });
}

function renderTrends(ideas, fmt) {
  const list = document.getElementById("trend-list");
  if (!list) return;
  list.textContent = "";
  ideas.forEach((idea) => {
    const card = node("article", "trend-card");
    card.appendChild(node("span", "tag", idea.campaign.toUpperCase() + " · SCORE " + idea.score + " · " + idea.source.replaceAll("_", " ")));
    card.appendChild(node("h4", null, idea.trend));
    card.appendChild(node("p", null, idea.title));
    card.appendChild(node("span", "score", idea.cta + " · " + idea.url));

    const actions = node("div", "card-actions");
    const renderButton = node("button", null, "Render " + (fmt === "vertical" ? "9:16" : fmt === "square" ? "1:1" : "16:9"));
    renderButton.addEventListener("click", () => generate(idea.campaign, fmt));
    const link = node("a", "download", "Open CTA page");
    link.href = idea.url;
    link.target = "_blank";
    link.rel = "noopener";
    actions.appendChild(renderButton);
    actions.appendChild(link);
    card.appendChild(actions);
    list.appendChild(card);
  });
}

async function scanTrends() {
  const button = document.getElementById("scan-trends");
  const status = document.getElementById("trend-status");
  if (!button || !status) return;
  button.disabled = true;
  status.textContent = "Scanning YouTube and Google Trends for colour diamond demand.";
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 20000);
  try {
    const res = await fetch("/api/trends?limit=6&format=vertical", { signal: controller.signal });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || "Trend scan failed");
    renderTrends(data.ideas || [], data.format || "vertical");
    renderGrowth(data.growth);
    status.textContent = "Found " + (data.ideas || []).length + " brand-safe ideas for " + (data.region || "US") + ". Render one, then use scripts/auto_trending.py to prepare or upload it.";
  } catch (err) {
    status.textContent = err.name === "AbortError" ? "Trend scan timed out. Evergreen ideas are still available." : (err.message || "Trend scan failed.");
  } finally {
    clearTimeout(timer);
    button.disabled = false;
  }
}

const scanButton = document.getElementById("scan-trends");
if (scanButton) scanButton.addEventListener("click", scanTrends);
scanTrends();
