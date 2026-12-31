const mapStyles = [
  {
    featureType: "poi.attraction",
    stylers: [
      {
        visibility: "off",
      },
    ],
  },
  {
    featureType: "poi.business",
    stylers: [
      {
        visibility: "off",
      },
    ],
  },
  {
    featureType: "poi.government",
    stylers: [
      {
        visibility: "simplified",
      },
    ],
  },
  {
    featureType: "poi.medical",
    stylers: [
      {
        visibility: "simplified",
      },
    ],
  },
  {
    featureType: "poi.park",
    stylers: [
      {
        visibility: "simplified",
      },
    ],
  },
  {
    featureType: "poi.place_of_worship",
    stylers: [
      {
        visibility: "off",
      },
    ],
  },
  {
    featureType: "poi.school",
    stylers: [
      {
        visibility: "simplified",
      },
    ],
  },
  {
    featureType: "poi.sports_complex",
    stylers: [
      {
        visibility: "off",
      },
    ],
  },
];
// biome-ignore lint/correctness/noUnusedVariables: called from another file
function createBaseMap() {
  const baseMap = new google.maps.Map(
    document.getElementById("map-container"),
    {
      zoom: 14,
      center: new google.maps.LatLng(41.794295, -87.590701),
      mapTypeId: "terrain",
      styles: mapStyles,
    },
  );
  baseMap.data.loadGeoJson("/static/ucpd_patrol_area.geojson");
  baseMap.data.setStyle({ strokeColor: "#800000", strokeWeight: 3 });
  return baseMap;
}
