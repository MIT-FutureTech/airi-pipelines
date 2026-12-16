/**
 * Save files from links marked with `data-download-name` under that name.
 * Browsers ignore the `download` attribute for files on another domain, such
 * as Webflow's asset CDN, whose file names start with an asset ID.
 */
export function nameDownloads(root: ParentNode): void {
  for (const link of root.querySelectorAll<HTMLAnchorElement>(
    "a[data-download-name]",
  )) {
    const name = link.dataset.downloadName;
    if (name === undefined || name === "") {
      throw new Error(`A download link has no file name: ${link.href}`);
    }
    link.addEventListener("click", (event) => {
      event.preventDefault();
      saveAs(link.href, name).catch(() => {
        window.location.assign(link.href);
      });
    });
  }
}

async function saveAs(url: string, name: string): Promise<void> {
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Download failed with status ${response.status}: ${url}`);
  }
  const objectUrl = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = name;
  anchor.click();
  // Firefox cancels the download if the URL is revoked straight away.
  setTimeout(() => URL.revokeObjectURL(objectUrl), 10_000);
}
