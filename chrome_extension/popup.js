const statusEl = document.getElementById("status");

function setStatus(message) {
  statusEl.textContent = message;
}

async function applyToActiveTab(filterType) {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });

    if (!tab || !tab.id) {
      setStatus("No active tab found.");
      return;
    }

    await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: (type) => {
        const filterId = "cb-screen-filter-svg";
        const oldSvg = document.getElementById(filterId);
        if (oldSvg) oldSvg.remove();

        if (type === "reset") {
          document.documentElement.style.filter = "";
          return;
        }

        // Approximate display transforms; these are not medical-grade simulations.
        const matrices = {
          protanopia: [
            "0.567 0.433 0 0 0",
            "0.558 0.442 0 0 0",
            "0 0.242 0.758 0 0",
            "0 0 0 1 0"
          ].join(" "),
          deuteranopia: [
            "0.625 0.375 0 0 0",
            "0.700 0.300 0 0 0",
            "0 0.300 0.700 0 0",
            "0 0 0 1 0"
          ].join(" "),
          hybrid: [
            "0.596 0.404 0 0 0",
            "0.485 0.515 0 0 0",
            "0 0.250 0.750 0 0",
            "0 0 0 1 0"
          ].join(" ")
        };

        const matrix = matrices[type];
        if (!matrix) return;

        const svgNS = "http://www.w3.org/2000/svg";
        const svg = document.createElementNS(svgNS, "svg");
        svg.setAttribute("id", filterId);
        svg.setAttribute("aria-hidden", "true");
        svg.style.cssText = "position:absolute;width:0;height:0;overflow:hidden";

        const defs = document.createElementNS(svgNS, "defs");
        const filter = document.createElementNS(svgNS, "filter");
        filter.setAttribute("id", "cb-screen-filter");
        const colorMatrix = document.createElementNS(svgNS, "feColorMatrix");
        colorMatrix.setAttribute("type", "matrix");
        colorMatrix.setAttribute("values", matrix);

        filter.appendChild(colorMatrix);
        defs.appendChild(filter);
        svg.appendChild(defs);
        (document.body || document.documentElement).appendChild(svg);

        document.documentElement.style.filter = "url(#cb-screen-filter)";
      },
      args: [filterType]
    });

    setStatus(filterType === "reset" ? "Filter reset for this webpage." : `Applied ${filterType} filter to this webpage.`);
  } catch (error) {
    setStatus("Cannot apply filter on this tab. Try a normal website instead of a Chrome system page.");
    console.error(error);
  }
}

document.querySelectorAll("button[data-filter]").forEach((button) => {
  button.addEventListener("click", () => applyToActiveTab(button.dataset.filter));
});
