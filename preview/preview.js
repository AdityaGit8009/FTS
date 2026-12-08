const casePicker = document.querySelector("#case-picker");
const filter = document.querySelector("#row-filter");
const reportTitle = document.querySelector("#report-title");
const reportSummary = document.querySelector("#report-summary");
const metrics = document.querySelector("#metrics");
const headings = document.querySelector("#headings");
const body = document.querySelector("#results");
const status = document.querySelector("#result-count");

function element(tag, content) {
  const node = document.createElement(tag);
  node.textContent = content;
  return node;
}

function show(cases) {
  const report = cases[Number(casePicker.value)];
  reportTitle.textContent = report.name;
  reportSummary.textContent = report.summary;
  metrics.replaceChildren(...report.metrics.map(([label, value]) => {
    const card = document.createElement("div");
    card.append(element("dt", label), element("dd", value));
    return card;
  }));
  headings.replaceChildren(...report.columns.map((label) => {
    const heading = element("th", label);
    heading.scope = "col";
    return heading;
  }));

  const term = filter.value.trim().toLocaleLowerCase();
  const rows = report.rows.filter((row) => row.some((cell) => String(cell).toLocaleLowerCase().includes(term)));
  body.replaceChildren(...rows.map((row) => {
    const line = document.createElement("tr");
    line.append(...row.map((cell) => element("td", cell)));
    return line;
  }));
  status.textContent = rows.length
    ? `Showing ${rows.length} of ${report.rows.length} entries`
    : "No entries match the filter.";
}

try {
  const response = await fetch("./report.json");
  if (!response.ok) throw new Error("Sample report unavailable");
  const { cases } = await response.json();
  casePicker.replaceChildren(...cases.map((report, index) => {
    const option = element("option", report.name);
    option.value = String(index);
    return option;
  }));
  casePicker.disabled = filter.disabled = false;
  casePicker.addEventListener("change", () => {
    filter.value = "";
    show(cases);
  });
  filter.addEventListener("input", () => show(cases));
  show(cases);
} catch {
  status.textContent = "Sample report could not be loaded. Refresh to retry.";
}
