const loadingContainer = "#loading-visual-container";

// biome-ignore lint/correctness/noUnusedVariables: called from another file
function showLoadingContainer(inputStr) {
  document.querySelector("#loading-content").textContent = inputStr;
  // Using a setTimeout to trigger a DOM redraw

  setTimeout(() => {
    document.querySelector(loadingContainer).classList.add("loading");
  }, 0);
}

// biome-ignore lint/correctness/noUnusedVariables: called from another file
function hideLoadingContainer() {
  // Using a setTimeout to trigger a DOM redraw
  document.querySelector(loadingContainer).classList.remove("loading");
  setTimeout(() => {}, 0);
}
