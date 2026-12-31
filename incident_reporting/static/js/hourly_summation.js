let chart;

let selectedHours = [];
let selectedHoursBreakdown = [];

async function getIncidents() {
  const response = await fetch("/incidents/hourly");
  return response.json();
}

Highcharts.setOptions({
  chart: {
    style: {
      fontFamily: "Georgia, serif",
    },
  },
});

// biome-ignore lint/correctness/noUnusedVariables: called from another file
function createVisual() {
  chart = Highcharts.chart("visual-container", {
    colors: ["#800000"],
    chart: {
      type: "column",
    },
    loading: {
      style: {
        backgroundColor: "#ffffff",
        opacity: 0.9,
        textAlign: "center",
      },
    },
    lang: {
      thousandsSep: ",",
    },
    title: {
      text: "Frequency of Criminal Incidents Reported to UCPD by Hour",
      align: "center",
    },
    subtitle: {
      text: "Click the hour to see a breakdown by incident type",
      align: "center",
    },
    accessibility: {
      announceNewData: {
        enabled: true,
      },
    },
    legend: {
      enabled: false,
    },
    plotOptions: {
      series: {
        borderWidth: 0,
        dataLabels: {
          enabled: false,
        },
        events: {
          click: (e) => {
            if (e.point.drilldown) {
              chart.addSeriesAsDrilldown(
                e.point,
                selectedHoursBreakdown[e.point.index],
              );
            }
          },
        },
      },
    },
    tooltip: {
      headerFormat: '<span style="font-size:11px">{series.name}</span><br>',
      pointFormat: "{point.name}: <b>{point.y:.f}</b> Incidents<br/>",
    },
    xAxis: {
      type: "category",
    },
    yAxis: {
      title: {
        text: "Frequency of Incident Type(s)",
      },
    },
    drilldown: {
      breadcrumbs: {
        position: {
          align: "right",
        },
      },
    },
  });

  showLoadingContainer("Loading all season incident data...");

  getIncidents().then((r) => {
    const selectHours = (season) => {
      // The response names the all season counts "total".
      const name = season === "all" ? "total" : season;
      selectedHours = r[`${name}_hour_counts`];
      selectedHoursBreakdown = r[`${name}_breakdown_counts`];
    };

    selectHours("all");

    chart.addSeries({
      name: "Hour of Day",
      colorByPoint: true,
      data: selectedHours,
    });

    hideLoadingContainer();

    document
      .getElementById("season-select")
      .addEventListener("change", (event) => {
        const season = event.target.value;
        selectHours(season);

        const label = season === "all" ? "all season" : season;
        showLoadingContainer(`Loading ${label} incident data...`);

        setTimeout(() => {
          chart.drillUp();
          // TODO: Setting the data to empty is a hack that allows me to
          //  reset the drilldown.
          chart.series[0].setData([]);
          chart.series[0].setData(selectedHours);
          hideLoadingContainer();
        }, 1500);
      });
  });
}
