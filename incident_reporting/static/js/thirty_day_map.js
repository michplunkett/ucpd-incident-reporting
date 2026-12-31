let incidents = [];
let infoWindow;
let map;
const markers = [];

async function getMapIncidents() {
  const response = await fetch("/incidents/map");
  return response.json();
}

// Built from elements, so that UCPD text is never read as HTML.
function createInfoContent(incident) {
  const content = document.createElement("div");
  content.id = "content";

  const title = document.createElement("p");
  title.className = "incident-title";
  title.textContent = incident.incident;
  content.append(title);

  for (const [label, value] of [
    ["Predicted Address", incident.validated_address],
    ["Listed Address", incident.location],
    ["Reported Time", incident.occurred],
    ["UCPD ID", incident.ucpd_id],
    ["Description", incident.comments],
  ]) {
    const line = document.createElement("p");
    line.className = "incident-information";
    const name = document.createElement("b");
    name.textContent = `${label}:`;
    line.append(name, ` ${value}`);
    content.append(line);
  }

  return content;
}

function createMap() {
  map = createBaseMap();

  // Get incidents once the map is loaded
  getMapIncidents().then((r) => {
    incidents = r.incidents;

    incidents.forEach((incident) => {
      const marker = new google.maps.Marker({
        title: `${incident.incident} @ ${incident.occurred}`,
        position: new google.maps.LatLng(
          incident.validated_location[0],
          incident.validated_location[1],
        ),
        map: map,
      });

      // Add an info when a marker is clicked
      marker.addListener("click", () => {
        // If an info window is already open, close it
        if (infoWindow) {
          infoWindow.close();
        }

        infoWindow = new google.maps.InfoWindow({
          content: createInfoContent(incident),
          ariaLabel: "Uluru",
        });

        infoWindow.open({
          anchor: marker,
          map,
        });
      });

      marker.incidentTypes = incident.types;
      markers.push(marker);
    });
  });

  document
    .getElementById("incident-type")
    .addEventListener("change", (event) => {
      // Close the open info window when changing incident types
      if (infoWindow) {
        infoWindow.close();
        infoWindow = undefined;
      }

      const selectValue = event.target.value;
      markers.forEach((marker) => {
        const isShown =
          selectValue === "" || marker.incidentTypes.includes(selectValue);
        marker.setMap(isShown ? map : null);
      });
    });
}

window.initMap = createMap;
