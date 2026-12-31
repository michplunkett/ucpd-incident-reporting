const loadingContainer = "#loading-visual-container";

function showLoadingContainer(inputStr) {
  document.querySelector("#loading-content").innerText = inputStr;
  // Using a setTimeout to trigger a DOM redraw

  setTimeout(() => {
    document.querySelector(loadingContainer).classList.add("loading");
  }, 0);
}

function hideLoadingContainer() {
  // Using a setTimeout to trigger a DOM redraw
  document.querySelector(loadingContainer).classList.remove("loading");
  setTimeout(() => {}, 0);
}
