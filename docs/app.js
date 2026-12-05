const data=await fetch("data/dashboard.json").then(response=>response.json());
const formatNumber=d3.format(",");
const formatMonth=d3.timeFormat("%b %Y");
const parseMonth=d3.timeParse("%Y-%m");

d3.select("#update").text(`Data through ${data.summary.date_end}\nUpdated ${new Date(data.generated_at).toLocaleDateString()}`);

const metricData=[
  ["Issued approvals",formatNumber(data.summary.approvals)],
  [data.summary.latest_month,formatNumber(data.summary.latest_approvals)],
  ["Median processing",`${formatNumber(data.summary.latest_processing_days)} days`],
  ["Positive housing units",formatNumber(data.summary.housing_units)],
];

d3.select("#metrics")
  .selectAll("article")
  .data(metricData)
  .join("article")
  .attr("class","metric")
  .html(d=>`<span>${d[0]}</span><strong>${d[1]}</strong>`);

d3.select("#model-note").text(`Six-month holdout MAE: ${formatNumber(data.forecast_evaluation.mae)} approvals. Holdout MAPE: ${d3.format(".1%")(data.forecast_evaluation.mape)}.`);

const tooltip=d3.select(".tooltip");
function showTooltip(event,html){
  tooltip.style("left",`${event.clientX+14}px`).style("top",`${event.clientY+14}px`).style("opacity",1).html(html);
}
function hideTooltip(){ tooltip.style("opacity",0); }

function lineChart(container,actual,key,forecast=null){
  const width=660;
  const height=360;
  const margin={top:24,right:24,bottom:46,left:62};
  const actualRows=actual.filter(d=>d[key]!==null).map(d=>({...d,date:parseMonth(d.month)}));
  const forecastRows=(forecast || []).map(d=>({...d,date:parseMonth(d.month)}));
  const all=[...actualRows,...forecastRows];
  const x=d3.scaleTime(d3.extent(all,d=>d.date),[margin.left,width-margin.right]);
  const y=d3.scaleLinear([0,d3.max(all,d=>d[key] ?? d.approvals)*1.12],[height-margin.bottom,margin.top]).nice();
  const svg=d3.select(container).append("svg").attr("viewBox",`0 0 ${width} ${height}`);

  svg.append("g").attr("class","axis").attr("transform",`translate(0,${height-margin.bottom})`).call(d3.axisBottom(x).ticks(6).tickFormat(d3.timeFormat("%b %Y")));
  svg.append("g").attr("class","axis").attr("transform",`translate(${margin.left},0)`).call(d3.axisLeft(y).ticks(6));
  svg.append("path").datum(actualRows).attr("fill","none").attr("stroke","#176b52").attr("stroke-width",2.7).attr("d",d3.line().x(d=>x(d.date)).y(d=>y(d[key])));

  svg.selectAll("circle.actual")
    .data(actualRows)
    .join("circle")
    .attr("class","actual")
    .attr("cx",d=>x(d.date)).attr("cy",d=>y(d[key])).attr("r",3.5).attr("fill","#176b52")
    .on("pointermove",(event,d)=>showTooltip(event,`${formatMonth(d.date)}<br><strong>${formatNumber(d[key])}</strong>`))
    .on("pointerleave",hideTooltip);

  if(forecastRows.length){
    const bridge=[{date:actualRows.at(-1).date,approvals:actualRows.at(-1).approvals},...forecastRows];
    svg.append("path").datum(bridge).attr("fill","none").attr("stroke","#d99933").attr("stroke-width",2.7).attr("stroke-dasharray","7 6").attr("d",d3.line().x(d=>x(d.date)).y(d=>y(d.approvals)));
    svg.selectAll("circle.forecast").data(forecastRows).join("circle").attr("class","forecast").attr("cx",d=>x(d.date)).attr("cy",d=>y(d.approvals)).attr("r",4).attr("fill","#d99933")
      .on("pointermove",(event,d)=>showTooltip(event,`${formatMonth(d.date)} forecast<br><strong>${formatNumber(d.approvals)}</strong>`))
      .on("pointerleave",hideTooltip);
  }
}

function barChart(){
  const rows=[...data.approval_types].sort((a,b)=>a.approvals-b.approvals);
  const width=680;
  const height=470;
  const margin={top:20,right:26,bottom:42,left:235};
  const svg=d3.select("#types-chart").append("svg").attr("viewBox",`0 0 ${width} ${height}`);
  const x=d3.scaleLinear([0,d3.max(rows,d=>d.approvals)],[margin.left,width-margin.right]);
  const y=d3.scaleBand(rows.map(d=>d.type),[height-margin.bottom,margin.top]).padding(.23);
  svg.selectAll("rect").data(rows).join("rect").attr("x",margin.left).attr("y",d=>y(d.type)).attr("width",d=>x(d.approvals)-margin.left).attr("height",y.bandwidth()).attr("rx",3).attr("fill","#176b52")
    .on("pointermove",(event,d)=>showTooltip(event,`${d.type}<br><strong>${formatNumber(d.approvals)}</strong> approvals`))
    .on("pointerleave",hideTooltip);
  svg.append("g").attr("class","axis").attr("transform",`translate(0,${height-margin.bottom})`).call(d3.axisBottom(x).ticks(5));
  svg.append("g").attr("class","axis").attr("transform",`translate(${margin.left},0)`).call(d3.axisLeft(y).tickSize(0));
}

lineChart("#trend-chart",data.monthly,"approvals",data.forecast);
lineChart("#processing-chart",data.monthly,"processing_days");
barChart();

