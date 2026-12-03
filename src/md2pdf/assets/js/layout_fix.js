/* md2pdf — Mermaid Renderer + Adaptive Portrait A4 Table & Diagram Layout Engine */

window.__md2pdfPrepare = async function (options) {
  const opts = Object.assign(
    {
      wideTableMode: "scale", // "scale" (consistent Portrait A4) | "auto-landscape"
      maxDiagramHeightPx: 860, // Safe single-page height inside A4 printable area
      contentWidthPx: 680,
    },
    options || {}
  );

  const report = {
    mermaidTotal: 0,
    mermaidRendered: 0,
    mermaidErrors: [],
    tablesTotal: 0,
    tablesAdjusted: 0,
  };

  // Wait for system fonts so CJK text width measurements are accurate
  if (document.fonts && document.fonts.ready) {
    try {
      await document.fonts.ready;
    } catch (_) {}
  }

  // 1. Render all Mermaid diagrams with unified light technical theme
  const mermaidBlocks = Array.from(document.querySelectorAll(".mermaid-block"));
  report.mermaidTotal = mermaidBlocks.length;

  if (mermaidBlocks.length > 0 && typeof window.mermaid !== "undefined") {
    const fontFamily =
      '"Inter", "Segoe UI", "Microsoft JhengHei", "PingFang TC", "Noto Sans TC", sans-serif';

    window.mermaid.initialize({
      startOnLoad: false,
      securityLevel: "loose",
      theme: "base",
      fontFamily: fontFamily,
      themeVariables: {
        background: "#fcfdfe",
        primaryColor: "#f1f5f9",
        primaryTextColor: "#0f172a",
        primaryBorderColor: "#94a3b8",
        secondaryColor: "#eff6ff",
        secondaryTextColor: "#1e3a8a",
        secondaryBorderColor: "#93c5fd",
        tertiaryColor: "#f8fafc",
        tertiaryTextColor: "#334155",
        tertiaryBorderColor: "#cbd5e1",
        lineColor: "#475569",
        textColor: "#1f2937",
        mainBkg: "#f8fafc",
        nodeBorder: "#94a3b8",
        clusterBkg: "#f8fafc",
        clusterBorder: "#cbd5e1",
        edgeLabelBackground: "#ffffff",
        actorBkg: "#f8fafc",
        actorBorder: "#94a3b8",
        actorTextColor: "#0f172a",
        actorLineColor: "#94a3b8",
        signalColor: "#334155",
        signalTextColor: "#1f2937",
        labelBoxBkgColor: "#eff6ff",
        labelBoxBorderColor: "#93c5fd",
        noteBkgColor: "#fffbeb",
        noteBorderColor: "#fcd34d",
        noteTextColor: "#78350f",
        fontSize: "13px",
      },
      flowchart: {
        htmlLabels: true,
        useMaxWidth: false,
        curve: "basis",
        padding: 14,
      },
      sequence: {
        useMaxWidth: false,
        wrap: true,
        diagramMarginX: 16,
        diagramMarginY: 10,
      },
      gantt: {
        useMaxWidth: false,
        fontSize: 12,
      },
      er: {
        useMaxWidth: false,
      },
      class: {
        useMaxWidth: false,
      },
    });

    for (let i = 0; i < mermaidBlocks.length; i++) {
      const block = mermaidBlocks[i];
      const idx = block.getAttribute("data-mermaid-index") || String(i + 1);
      const srcEl = block.querySelector(".mermaid-source");
      const stageEl = block.querySelector(".mermaid-stage");
      const code = srcEl ? srcEl.textContent.trim() : "";

      if (!code || !stageEl) continue;

      try {
        const renderId = `md2pdf-mermaid-${idx}-${Date.now()}`;
        const result = await window.mermaid.render(renderId, code);
        stageEl.innerHTML = result.svg;
        report.mermaidRendered += 1;

        // Fit SVG cleanly inside Portrait A4 without blowing up small diagrams
        const svg = stageEl.querySelector("svg");
        if (svg) {
          svg.removeAttribute("style");
          let natW = 0;
          let natH = 0;

          const vb = svg.getAttribute("viewBox");
          if (vb) {
            const parts = vb.trim().split(/[\s,]+/).map(Number);
            if (parts.length === 4 && parts[2] > 0 && parts[3] > 0) {
              natW = parts[2];
              natH = parts[3];
            }
          }
          if (!natW || !natH) {
            const rect = svg.getBoundingClientRect();
            natW = rect.width || opts.contentWidthPx;
            natH = rect.height || 300;
          }

          const stageWidth = stageEl.clientWidth || opts.contentWidthPx - 24;
          const maxH = opts.maxDiagramHeightPx;

          // Compute uniform scale <= 1.0 (never upscale small diagrams!)
          const scaleW = stageWidth / natW;
          const scaleH = maxH / natH;
          const scale = Math.min(1, scaleW, scaleH);

          const finalW = Math.max(1, Math.floor(natW * scale));
          const finalH = Math.max(1, Math.floor(natH * scale));

          svg.setAttribute("width", `${finalW}px`);
          svg.setAttribute("height", `${finalH}px`);
          svg.style.width = `${finalW}px`;
          svg.style.height = `${finalH}px`;
          svg.style.maxWidth = "100%";
        }
      } catch (err) {
        const message = err && err.message ? err.message : String(err);
        report.mermaidErrors.push({ index: Number(idx), message });

        const errBox = document.createElement("div");
        errBox.className = "mermaid-error";
        errBox.innerHTML =
          `<div class="mermaid-error-title">Mermaid Diagram #${idx} Render Error</div>` +
          `<div class="mermaid-error-msg"></div>` +
          `<pre></pre>`;
        errBox.querySelector(".mermaid-error-msg").textContent = message;
        errBox.querySelector("pre").textContent = code;
        stageEl.innerHTML = "";
        stageEl.appendChild(errBox);
      }
    }
  }

  // 2. Wrap tables & auto-fit wide tables for consistent Portrait A4 readability
  const tables = Array.from(document.querySelectorAll(".doc-body table"));
  report.tablesTotal = tables.length;

  const numericRe = /^[+\-−]?\$?\d[\d,.]*%?$/;

  for (const table of tables) {
    // Wrap table if not already wrapped
    let wrap = table.parentElement;
    if (!wrap || !wrap.classList.contains("table-wrap")) {
      wrap = document.createElement("div");
      wrap.className = "table-wrap";
      table.parentNode.insertBefore(wrap, table);
      wrap.appendChild(table);
    }

    // Auto right-align purely numeric columns for cleaner readability
    const rows = Array.from(table.querySelectorAll("tbody tr"));
    const headerCells = Array.from(table.querySelectorAll("thead th"));
    if (rows.length > 0 && headerCells.length > 0) {
      for (let col = 0; col < headerCells.length; col++) {
        let nonEmpty = 0;
        let numeric = 0;
        for (const r of rows) {
          const cell = r.children[col];
          if (!cell) continue;
          const txt = cell.textContent.trim();
          if (!txt || txt === "-" || txt === "—" || txt === "N/A") continue;
          nonEmpty += 1;
          if (numericRe.test(txt)) numeric += 1;
        }
        if (nonEmpty > 0 && numeric / nonEmpty >= 0.85) {
          headerCells[col].classList.add("num-cell");
          for (const r of rows) {
            if (r.children[col]) r.children[col].classList.add("num-cell");
          }
        }
      }
    }

    // Measure natural overflow against container width
    const availableWidth = wrap.clientWidth || opts.contentWidthPx;
    const colCount = headerCells.length || (rows[0] ? rows[0].children.length : 0);

    // Step 2a: Progressive compact classes for dense/wide tables
    let adjusted = false;
    if (colCount >= 6 || table.scrollWidth > availableWidth + 2) {
      table.classList.add("table-compact-1");
      adjusted = true;
    }
    if (colCount >= 8 || table.scrollWidth > availableWidth + 2) {
      table.classList.remove("table-compact-1");
      table.classList.add("table-compact-2");
      adjusted = true;
    }
    if (colCount >= 10 || table.scrollWidth > availableWidth + 2) {
      table.classList.remove("table-compact-2");
      table.classList.add("table-compact-3");
      adjusted = true;
    }

    // Step 2b: If table STILL overflows available width, apply proportional zoom (Portrait A4 Option A)
    // or optional auto-landscape if user explicitly enabled it.
    if (table.scrollWidth > availableWidth + 2) {
      if (opts.wideTableMode === "auto-landscape") {
        wrap.classList.add("wide-landscape-section");
      } else {
        const ratio = Math.max(0.55, availableWidth / table.scrollWidth);
        table.style.zoom = ratio.toFixed(3);
      }
      adjusted = true;
    }

    if (adjusted) {
      report.tablesAdjusted += 1;
    }
  }

  // 3. Avoid page-breaking inside short code blocks, allow breaking inside very long ones
  const codeBlocks = Array.from(document.querySelectorAll(".code-block"));
  for (const cb of codeBlocks) {
    if (cb.getBoundingClientRect().height > 420) {
      cb.style.breakInside = "auto";
      cb.style.pageBreakInside = "auto";
    }
  }

  return report;
};
