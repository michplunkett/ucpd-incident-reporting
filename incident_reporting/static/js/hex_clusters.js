// Yellow to dark red, from the fewest to the most incidents in a hexagon.
const hexColors = ["#ffeda0", "#feb24c", "#fd8d3c", "#e31a1c", "#800026"];

let clusters = {};
let hexagons = [];
let infoWindow;
let map;

async function getClusters() {
  const response = await fetch("/incidents/clusters");
  if (!response.ok) {
    throw new Error(`Cluster request failed: ${response.status}`);
  }
  return response.json();
}

function hexColor(count, lowest, highest) {
  const share =
    highest === lowest ? 1 : (count - lowest) / (highest - lowest);
  return hexColors[Math.round(share * (hexColors.length - 1))];
}

function drawHexagons() {
  const category = document.getElementById("category-select").value;
  const season = document.getElementById("season-select").value;
  const bins = clusters[category][season];
  const counts = bins.map((bin) => bin.count);
  const lowest = Math.min(...counts);
  const highest = Math.max(...counts);

  infoWindow.close();
  for (const hexagon of hexagons) {
    hexagon.setMap(null);
  }

  hexagons = bins.map((bin) => {
    const hexagon = new google.maps.Polygon({
      paths: bin.path,
      map: map,
      fillColor: hexColor(bin.count, lowest, highest),
      fillOpacity: 0.85,
      strokeColor: "#000000",
      strokeWeight: 1,
    });
    hexagon.addListener("click", (event) => {
      infoWindow.setContent(
        `<p class="incident-title">${bin.count} incidents</p>`,
      );
      infoWindow.setPosition(event.latLng);
      infoWindow.open(map);
    });
    return hexagon;
  });

  document.getElementById("hex-summary").innerText = bins.length
    ? `Incidents per hexagon: ${lowest} (yellow) to ${highest} (dark red).`
    : "Not enough clustered incidents to show for this selection.";
}

function createMap() {
  map = createBaseMap();
  infoWindow = new google.maps.InfoWindow();

  showLoadingContainer("Loading incident cluster data...");

  getClusters()
    .then((response) => {
      clusters = response;
      drawHexagons();
      hideLoadingContainer();

      for (const id of ["season-select", "category-select"]) {
        document.getElementById(id).addEventListener("change", drawHexagons);
      }
    })
    .catch(() => {
      showLoadingContainer(
        "The cluster data could not be loaded. Please refresh the page.",
      );
    });
}

window.initMap = createMap;
