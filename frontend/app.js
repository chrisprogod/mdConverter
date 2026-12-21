// Uploads the file to OUR backend (never to Datalab directly: the API key stays on the server),
// then polls our backend for the job's status every second.

const form = document.getElementById("upload-form");
const fileInput = document.getElementById("file");
const button = document.getElementById("convert-btn");
const progress = document.getElementById("progress");
const statusText = document.getElementById("status");
const result = document.getElementById("result");
const markdownEl = document.getElementById("markdown");
const downloadLink = document.getElementById("download");

function setStatus(text, isError = false) {
  statusText.textContent = text;
  statusText.classList.toggle("error", isError);
}

function showProgress(percent) {
  progress.hidden = false;
  if (percent === null || percent === undefined) {
    progress.removeAttribute("value"); // no value = animated "working…" bar
  } else {
    progress.value = percent;
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = fileInput.files[0];
  if (!file) return;

  button.disabled = true;
  result.hidden = true;
  showProgress(null);
  setStatus(`Uploading ${file.name}…`);

  try {
    const body = new FormData();
    body.append("file", file);
    const resp = await fetch("/api/jobs", { method: "POST", body });
    if (!resp.ok) throw new Error((await resp.json()).detail || resp.statusText);
    const { job_id } = await resp.json();
    await pollJob(job_id);
  } catch (err) {
    progress.hidden = true;
    setStatus(`Error: ${err.message}`, true);
  } finally {
    button.disabled = false;
  }
});

async function pollJob(jobId) {
  while (true) {
    const resp = await fetch(`/api/jobs/${jobId}`);
    if (!resp.ok) throw new Error(`Lost track of the job (${resp.status})`);
    const job = await resp.json();

    if (job.status === "done") {
      showProgress(100);
      setStatus("Done.");
      markdownEl.textContent = job.markdown;
      downloadLink.href = `/api/jobs/${jobId}/download`;
      result.hidden = false;
      return;
    }
    if (job.status === "error") {
      throw new Error(job.error || "Conversion failed");
    }

    showProgress(job.progress);
    setStatus(job.progress == null ? "Converting…" : `Converting… ${job.progress}%`);
    await new Promise((r) => setTimeout(r, 1000));
  }
}
