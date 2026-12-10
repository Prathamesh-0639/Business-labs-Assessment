const answerArea = document.getElementById("answer-area");
let currentTaskId = null;
let currentQuestion = "";

async function readApiResponse(response) {
  const body = await response.text();
  let data;
  try {
    data = body ? JSON.parse(body) : {};
  } catch {
    data = { detail: body || `Request failed with status ${response.status}.` };
  }
  if (!response.ok) {
    throw new Error(data.detail || `Request failed with status ${response.status}.`);
  }
  return data;
}

function makeAnswerCard(data) {
  const card = document.createElement("section");
  card.className = "answer-card";
  const label = document.createElement("p");
  label.className = "answer-label";
  label.textContent = data.needs_human ? "HUMAN FOLLOW-UP" : "GROUNDED ANSWER";
  const answer = document.createElement("p");
  answer.textContent = data.answer;
  card.append(label, answer);

  if (data.sources.length) {
    const heading = document.createElement("strong");
    heading.textContent = "Sources";
    const list = document.createElement("ul");
    list.className = "sources";
    for (const source of data.sources) {
      const item = document.createElement("li");
      const link = document.createElement("a");
      link.href = source.url;
      link.target = "_blank";
      link.rel = "noreferrer";
      link.textContent = source.title;
      item.append(link);
      list.append(item);
    }
    card.append(heading, list);
  }

  const meta = document.createElement("p");
  meta.className = "answer-meta";
  const tokens = data.token_usage;
  meta.textContent = `Response time ${data.latency_ms} ms · ${tokens.input_tokens + tokens.output_tokens} Claude tokens`;
  card.append(meta);
  return card;
}

async function refreshStats() {
  const response = await fetch("/api/stats");
  if (!response.ok) throw new Error("Could not load knowledge statistics.");
  const data = await response.json();
  document.getElementById("article-count").textContent = data.active_articles;
  document.getElementById("task-count").textContent = data.open_expert_tasks;
}

async function showServiceStatus() {
  const response = await fetch("/api/health");
  if (!response.ok) throw new Error("API health check failed.");
  const data = await response.json();
  const status = document.getElementById("health-status");
  status.textContent = data.provider_configured
    ? `API ready · ${data.provider} connected`
    : `API ready · ${data.provider} key not set`;
}

document.getElementById("ask-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = document.getElementById("ask-button");
  currentQuestion = document.getElementById("question").value.trim();
  currentTaskId = null;
  document.getElementById("expert-form-wrap").classList.add("hidden");
  answerArea.replaceChildren();
  button.disabled = true;
  button.textContent = "Searching…";

  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: currentQuestion }),
    });
    const data = await readApiResponse(response);
    answerArea.append(makeAnswerCard(data));
    if (data.needs_human) {
      currentTaskId = data.task_id;
      document.getElementById("expert-form-wrap").classList.remove("hidden");
    }
    await refreshStats();
  } catch (error) {
    const message = document.createElement("p");
    message.className = "answer-card";
    message.textContent = error.message;
    answerArea.append(message);
  } finally {
    button.disabled = false;
    button.textContent = "Find an answer";
  }
});

document.getElementById("save-expert-answer").addEventListener("click", async () => {
  const answer = document.getElementById("expert-answer").value.trim();
  const button = document.getElementById("save-expert-answer");
  button.disabled = true;
  try {
    const response = await fetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: currentQuestion,
        answer,
        task_id: currentTaskId,
      }),
    });
    const data = await readApiResponse(response);
    document.getElementById("expert-form-wrap").classList.add("hidden");
    document.getElementById("expert-answer").value = "";
    const notice = document.createElement("p");
    notice.className = "answer-meta";
    notice.textContent = "Verified expert answer saved and searchable.";
    answerArea.append(notice);
    await refreshStats();
  } catch (error) {
    window.alert(error.message);
  } finally {
    button.disabled = false;
  }
});

document.getElementById("sync-button").addEventListener("click", async () => {
  const button = document.getElementById("sync-button");
  const status = document.getElementById("sync-status");
  button.disabled = true;
  try {
    const response = await fetch("/api/sync", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ limit: Number(document.getElementById("sync-limit").value) }),
    });
    const data = await readApiResponse(response);
    status.textContent = "Sync started. This may take a little while; checking progress…";
    const timer = window.setInterval(async () => {
      try {
        const poll = await fetch("/api/sync/status");
        const state = await poll.json();
        status.textContent = state.message;
        if (state.status !== "running" && state.status !== "queued") {
          window.clearInterval(timer);
          button.disabled = false;
          if (state.result) {
            const result = state.result;
            status.textContent = `Finished: ${result.updated} updated, ${result.remaining} still queued, ${result.removed} removed.`;
            if (result.errors.length) status.textContent += ` ${result.errors.length} page(s) need retry.`;
          }
          await refreshStats();
        }
      } catch (error) {
        window.clearInterval(timer);
        status.textContent = error.message;
        button.disabled = false;
      }
    }, 1200);
  } catch (error) {
    status.textContent = error.message;
    button.disabled = false;
  }
});

Promise.all([showServiceStatus(), refreshStats()]).catch((error) => {
  document.getElementById("health-status").textContent = error.message;
});
