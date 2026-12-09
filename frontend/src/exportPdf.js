// "Export PDF" on the Applications page: saves the applications on screen as a PDF table.
// The page loads this file only when the button is clicked, so jsPDF (a big library) isn't
// downloaded with the rest of the app.
import { jsPDF } from "jspdf";
import { autoTable } from "jspdf-autotable";
import { formatDate, isGhosted, todayIso } from "./format.js";

const COLUMNS = ["Job", "Company", "Applied", "Via", "First reply", "Status"];

// Colors from styles.css, as RGB: the text, the accent, and each status pill's text color.
const TEXT = [17, 24, 39];
const TEXT_2 = [55, 65, 81];
const MUTED = [75, 85, 99];
const ACCENT = [79, 70, 229];
const GHOSTED = [146, 64, 14];
const STATUS_COLORS = {
  Applied: [55, 65, 81],
  Screen: [7, 89, 133],
  Interview: [91, 33, 182],
  Offer: [146, 64, 14],
  Accepted: [22, 101, 52],
  Rejected: [153, 27, 27],
  Declined: [75, 85, 99],
  Withdrawn: [75, 85, 99],
};

// rows: the applications on screen. total: how many you have in all.
// shown: the filter and search in words ("Open, search "intern""), or "" when everything is listed.
export function exportApplicationsPdf(rows, { name, total, shown }) {
  const doc = new jsPDF({ unit: "pt", format: "letter" }); // 612 x 792 points (72 to an inch)
  const margin = 40;
  const pageWidth = doc.internal.pageSize.getWidth();
  const pageHeight = doc.internal.pageSize.getHeight();

  const count = shown ? `${rows.length} of ${total} applications (${shown})` : `${rows.length} applications`;
  doc.setFont("helvetica", "bold").setFontSize(20).setTextColor(...TEXT);
  doc.text("Applications", margin, 56);
  doc.setFont("helvetica", "normal").setFontSize(10).setTextColor(...MUTED);
  doc.text([name, count, `Exported ${formatDate(todayIso())}`].filter(Boolean).join(" · "), margin, 74);

  autoTable(doc, {
    startY: 92,
    margin: { left: margin, right: margin, bottom: 50 },
    head: [COLUMNS],
    body: rows.map((app) => [
      app.title,
      app.company,
      formatDate(app.applied_on),
      app.applied_via,
      isGhosted(app) ? "Ghosted" : formatDate(app.responded_on),
      app.status,
    ]),
    styles: { font: "helvetica", fontSize: 9, cellPadding: 6, textColor: TEXT_2 },
    headStyles: { fillColor: ACCENT, textColor: 255, fontStyle: "bold" },
    alternateRowStyles: { fillColor: [249, 250, 251] },
    // The dates, the source and the status (all short) stay on one line; the job and company wrap when they're long.
    columnStyles: { 2: { cellWidth: "wrap" }, 3: { cellWidth: "wrap" }, 4: { cellWidth: "wrap" }, 5: { cellWidth: "wrap" } },
    // Each status in its pill's color, as on screen, and "Ghosted" in its badge's color.
    didParseCell: ({ section, column, cell }) => {
      if (section !== "body") return;
      if (COLUMNS[column.index] === "Status") {
        cell.styles.textColor = STATUS_COLORS[cell.raw];
        cell.styles.fontStyle = "bold";
      }
      if (COLUMNS[column.index] === "First reply" && cell.raw === "Ghosted") cell.styles.textColor = GHOSTED;
    },
  });

  // Page numbers, now that the table has made all the pages.
  const pages = doc.getNumberOfPages();
  doc.setFontSize(9).setTextColor(...MUTED);
  for (let page = 1; page <= pages; page++) {
    doc.setPage(page);
    doc.text("JobTrail", margin, pageHeight - 24);
    doc.text(`Page ${page} of ${pages}`, pageWidth - margin, pageHeight - 24, { align: "right" });
  }

  doc.save(`jobtrail-applications-${todayIso()}.pdf`);
}
