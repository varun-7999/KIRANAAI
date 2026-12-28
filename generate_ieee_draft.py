from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


OUTPUT = Path(__file__).with_name("KiranaAI_Research_Paper_IEEE_Strengthened.docx")

TITLE = "KiranaAI: A Prototype for Demand Forecasting and Inventory Decision Support in Small Retail Stores"
AUTHOR_LINES = [
    "[Author Name(s)]",
    "[Department and Institution]",
    "Bhopal, India | [Corresponding author email]",
]
ABSTRACT = (
    "Small grocery retailers often make replenishment decisions from memory and handwritten sales records. "
    "This can contribute to stockouts, excess perishable inventory, and missed opportunities to respond to "
    "changes in demand. This paper presents KiranaAI, a prototype designed to turn basic item-level sales "
    "history into short-horizon demand estimates and practical inventory alerts. The system combines a React "
    "shopkeeper interface, an Express and MongoDB service, and a Python forecasting service. Its data pipeline "
    "standardizes daily sales, fills missing item dates with zero sales, and computes lagged, rolling, calendar, "
    "festival, and optional weather features. Alerts translate forecasts into reorder suggestions or perishable "
    "risk prompts; a separate opt-in customer workflow is intended to support discount notifications. We report "
    "an exploratory benchmark produced by the prototype on its bundled demonstration file: 28 observations "
    "covering two items over 14 days. The lowest observed WAPE was 3.35% for ARIMA and the lag-7 baseline; "
    "the Prophet entry used the lag-7 fallback because the training history was too short. These figures are "
    "not evidence of general forecasting accuracy: the test interval is only three days, and tree-model tuning "
    "uses that same interval. The paper therefore focuses on system design, implementation status, and a more "
    "rigorous evaluation plan rather than a claim of field validation."
)
KEYWORDS = "Retail demand forecasting, inventory decision support, time-series features, perishable goods, small retailers"

SECTIONS = [
    (
        "I. INTRODUCTION",
        [
            "Small independent grocery shops operate with limited time, limited storage, and uneven access to digital planning tools. A shopkeeper may know which products usually sell, but a sudden change in weather, a local festival, a school holiday, or a supplier delay can make yesterday's intuition unreliable. Replenishing too little risks a lost sale; replenishing too much can tie up working capital and, for short-life goods, create avoidable waste. These trade-offs motivate practical tools that work with modest sales histories rather than requiring an enterprise resource planning system.",
            "KiranaAI is a prototype for short-horizon demand estimation and inventory decision support. Its intended workflow is deliberately simple: a retailer uploads a CSV or enters a day's sales, reviews a seven- or fourteen-day estimate, and receives a prioritized restock list. A second workflow lets customers voluntarily follow products and receive an email when a retailer creates a discount. The notification idea connects an inventory signal to a possible action for perishable stock, while keeping customer consent explicit.",
            "This work makes four contributions. First, it describes a modular prototype that separates the shopkeeper interface, web and data service, and forecasting service. Second, it implements a reproducible cleaning and feature pipeline that fills missing dates and shifts lag and rolling features to avoid using the target day's sales as an input. Third, it records a small exploratory comparison of classical and tree-based forecasting approaches using RMSE, sMAPE, and WAPE. Fourth, it documents implementation gaps that matter before any accuracy or impact claim can be made, including the small demonstration sample, selection bias in tuning, and incomplete integration of weather and festival features into live inference.",
            "The central research question is therefore scoped as follows: can a lightweight, modular prototype convert basic item-level sales histories into understandable forecast and inventory actions, and what does an initial software-level benchmark reveal about the next evaluation steps? The present study answers the first part at the prototype level only. It does not claim that KiranaAI has yet improved sales, reduced waste, or achieved a target error rate in operating shops."
        ],
    ),
    (
        "II. BACKGROUND AND RELATED WORK",
        [
            "Retail demand is a time-series problem with multiple sources of variation. A useful forecast must be evaluated on observations that occur after the data used to fit it; random shuffling can leak temporal information and produce an unrealistically optimistic estimate. Standard forecasting practice recommends chronological holdouts or rolling-origin evaluation, with the choice of error metric matched to the decision being supported [1]. This consideration is especially important when the final test period is short or when products have different sales scales.",
            "Classical approaches such as autoregressive integrated moving average (ARIMA) model temporal structure in a series and can provide a useful reference point when item history is sufficient [1]. Prophet was designed to provide interpretable trend and seasonal components with calendar effects [2]. Gradient-boosted decision trees offer a different approach: lagged sales and contextual variables are represented as tabular features. XGBoost provides a regularized boosting framework [3], while LightGBM uses a histogram-based tree learner designed for efficiency [4]. Neither family removes the need for careful time-based validation; model flexibility can increase overfitting when the number of observations is small.",
            "Forecast metrics also have different interpretations. RMSE gives larger errors more influence and remains in the units of demand. sMAPE expresses error relative to the combined magnitude of actual and predicted values, while WAPE aggregates absolute errors relative to total actual demand. No single metric captures stockout cost, spoilage, or cash tied up in inventory. A production evaluation should therefore report multiple forecasting measures and operational outcomes, and should define how zero-demand periods are handled [5].",
        ],
    ),
    (
        "III. SYSTEM DESIGN",
        [
            "The prototype uses three service boundaries. The client is a React single-page application styled for mobile use. It provides sales entry and CSV selection, a demand view, traffic-light alerts, and customer/offer controls. The Node.js and Express service defines routes for sales import and manual entry, forecast orchestration, customer registration, and discounts. MongoDB documents are modeled with Mongoose for retailer accounts, customers, products, sales records, and forecast logs. The Python service uses FastAPI and Pydantic for request validation and contains the cleaning, feature, benchmark, weather-adapter, and inference modules.",
            "The principal data record contains a date, item identifier and name, category, units sold, current stock, and a perishable flag. Cleaning parses and normalizes dates, coerces sales and stock to nonnegative numeric values, removes duplicate item-date records, and reindexes each item to a daily calendar. Missing dates are assigned zero sales. For model features, the pipeline computes lag_1, lag_7, and lag_14, plus a seven-day rolling mean and standard deviation. The rolling statistics are computed from a one-day-shifted series, so a row's features do not include that row's target. Calendar variables include weekday, weekend, month, days to a listed festival, and a festival-week indicator.",
            "The alert engine compares predicted horizon demand with current stock. RED is raised when expected demand exceeds stock, with a suggested order quantity equal to the ceiling of the shortfall. YELLOW is raised when an item is perishable and stock exceeds 1.2 times forecast demand; the interface suggests considering a discount. Otherwise the alert is GREEN. These thresholds are transparent prototype rules, not empirically calibrated economic policies. A retailer may have supplier lead times, case-pack constraints, minimum order quantities, or expiry dates that are not represented in this rule set.",
            "The customer promotion path is separate from forecasting. A customer can provide contact details, select a followed item, and explicitly opt in to email offers. The retailer can configure a percentage and expiry date. Email delivery depends on SMTP configuration. The browser has a local demo mode that stores entries in local storage and shows estimates when the API is unavailable; this mode is not a substitute for server persistence and does not send notifications."
        ],
    ),
    (
        "IV. DATA AND EVALUATION METHOD",
        [
                    "The bundled file, demo_kirana.csv, contains 28 item-day rows: 14 consecutive dates for a dairy item (Milk Packet 500ml) and 14 for a beverage item (Masala Tea 250g), dated November 1 through November 14, 2026. It exercises parsing, daily reindexing, feature construction, and API contracts but is not a field study or representative shop benchmark.",
            "A stronger experiment uses the public UCI Online Retail II source [8]. After removing cancelled invoices and limiting the source to United Kingdom transactions, positive quantities were aggregated to daily item demand. Non-sale days were reindexed to zero. Five recurring StockCodes were selected, yielding 180 calendar days from January 18 to July 16, 2011.",
            "Evaluation follows a rolling-origin design with 60 training days, 14 validation days, and 14 untouched test days in each fold. Seven folds were created at 14-day steps. XGBoost and LightGBM hyperparameters were selected only on each fold's validation window; selected models were refitted on train plus validation before the test window was predicted. The first rolling benchmark used lag-7, ARIMA(1,1,1), Prophet with weekly seasonality, XGBoost, and LightGBM.",
            "The OpenWeatherMap adapter can retrieve daily forecast data and the feature pipeline accepts weather, but live prediction currently uses default weather and festival feature values. The bundled festival calendar is curated static data and is not regionally validated. Consequently, these experiments do not measure weather or local-festival effects."
        ],
    ),
    (
        "V. PRELIMINARY RESULTS",
        [
            "Table I reproduces the bundled-demo benchmark. It is useful as a pipeline check but not as proof of real-shop accuracy. Table II reports the stronger public-retail rolling benchmark.",
            "Across seven untouched test folds, LightGBM had the lowest mean WAPE at 121.42%, followed by ARIMA at 146.03%, Prophet at 154.71%, Lag-7 at 159.05%, and XGBoost at 180.12%. LightGBM also had the lowest mean RMSE at 279.58 units. These values are not evidence that the system meets a 15% error target; sparse and volatile item-day demand, wholesale quantities, and many zero-sales days make WAPE and sMAPE unusually sensitive.",
            "The public result is more credible than the two-item demo because it spans seven folds and multiple recurring products, yet it still does not represent kirana-store demand. It evaluates a multi-product retail transactions source rather than a field collection from local grocery shops. The table should therefore support a conclusion about benchmark behavior and system architecture, not a claim of validated store-level operational performance.",
            "Fig. 2 shows the working prototype dashboard. The interface presents aggregate seven-day bars and separate RED, YELLOW, and GREEN counts. It is a software demonstration, not a measured usability or inventory-impact result."
        ],
    ),
    (
        "VI. DISCUSSION AND LIMITATIONS",
        [
            "The prototype demonstrates an end-to-end design direction: sales records can be normalized, converted to leakage-aware features, passed through a forecasting interface, and translated into actions a shopkeeper can understand. The traffic-light presentation reduces the need for a retailer to interpret raw error measures. The discount workflow also offers a possible route for acting on excess perishable stock, provided that offers are optional, accurate, and limited to customers who have consented.",
            "Several engineering limitations currently constrain the evidence. The bundled benchmark is tiny and tuning in the original local test loop is not independent. The public benchmark adds rolling-origin strength, but UCI retail transactions represent a wholesale/online-retail environment rather than local kirana stores. It contains coarse item quantities, cancelled-order removal, sparse zero-sales periods, and no store inventory, spoilage, supplier lead time, or stockout labels. The live inference features do not yet incorporate weather or festival values, and a final model artifact should be retrained and persisted using an explicit production training rule.",
            "The cold-start path also needs a more precise description and implementation. The current inference fallback averages the item's own recent history; it is not yet a learned category-level model adjusted by weather or festivals. Operational forecasts should also account for lead time, opening hours, promotions, missing or erroneous records, and availability constraints. These factors can affect the decision even when a demand estimate is numerically accurate.",
            "A credible next evaluation should use a public retail dataset and, where permitted, de-identified sales from multiple local shops. It should define a data dictionary and cleaning log, use several rolling-origin cutoffs, tune only on training/validation windows, and preserve a final untouched test window. Results should include per-item and aggregate RMSE, sMAPE, and WAPE with explicit zero-demand handling. Decision outcomes should additionally track stockout rate, excess inventory, spoilage, and reorder cost. A separate usability study should assess whether shopkeepers understand and trust the alerts. Customer notifications should be evaluated for consent, delivery success, opt-out handling, and privacy before deployment.",
            "For these reasons, the current artifact is best described as an early prototype and not a deployed inventory system. The application has a local browser demo fallback; MongoDB-backed operation requires a configured database, and email delivery requires SMTP. No shopkeeper trial, customer study, or measured reduction in waste has been conducted for this manuscript."
        ],
    ),
    (
        "VII. CONCLUSION",
        [
            "This paper presented KiranaAI, a prototype that combines daily sales ingestion, leakage-aware time-series features, short-horizon forecasts, inventory alerts, and an opt-in discount workflow for small retail stores. Its bundled benchmark produced low errors on a very small demonstration sample, but the sample size, three-day test window, and test-set tuning prevent those values from supporting a general accuracy claim. The immediate research priority is a properly separated, multi-cutoff evaluation on longer and more representative sales histories, alongside integration tests for model artifacts, weather and festival inputs, persistence, and customer consent. Until that work is complete, KiranaAI should be treated as a promising software prototype rather than validated decision support."
        ],
    ),
]

REFERENCES = [
    "[1] R. J. Hyndman and G. Athanasopoulos, Forecasting: Principles and Practice, 3rd ed. Melbourne, Australia: OTexts, 2021.",
    "[2] S. J. Taylor and B. Letham, \"Forecasting at scale,\" The American Statistician, vol. 72, no. 1, pp. 37-45, 2018, doi: 10.1080/00031305.2017.1380080.",
    "[3] T. Chen and C. Guestrin, \"XGBoost: A scalable tree boosting system,\" in Proc. 22nd ACM SIGKDD Int. Conf. Knowledge Discovery and Data Mining, 2016, pp. 785-794, doi: 10.1145/2939672.2939785.",
    "[4] G. Ke et al., \"LightGBM: A highly efficient gradient boosting decision tree,\" in Advances in Neural Information Processing Systems, vol. 30, 2017, pp. 3146-3154.",
    "[5] R. J. Hyndman and A. B. Koehler, \"Another look at measures of forecast accuracy,\" International Journal of Forecasting, vol. 22, no. 4, pp. 679-688, 2006, doi: 10.1016/j.ijforecast.2006.03.001.",
    "[6] S. Makridakis, E. Spiliotis, and V. Assimakopoulos, \"Statistical and machine learning forecasting methods: Concerns and ways forward,\" PLoS ONE, vol. 13, no. 3, Art. no. e0194889, 2018, doi: 10.1371/journal.pone.0194889.",
    "[7] IEEE, \"Conference proceedings templates,\" IEEE Author Center. [Online]. Available: https://www.ieee.org/conferences/publishing/templates. Accessed: Dec. 23, 2026.",
    "[8] Chen, D., Sain, S. L., and Guo, K., \"Data mining for the online retail industry: A case study of RFM model-based customer segmentation using data mining,\" Journal of Database Marketing and Customer Strategy Management, 2012. UCI Online Retail II dataset DOI: 10.24432/C5CG6D."

]


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shade = OxmlElement("w:shd")
    shade.set(qn("w:fill"), fill)
    tc_pr.append(shade)


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    tr_pr.append(repeat)


def set_page_number(paragraph):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    text = OxmlElement("w:t")
    text.text = "1"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instruction, separate, text, end])


def set_columns(section, count=2, space=360):
    cols = section._sectPr.xpath("./w:cols")
    if cols:
        cols = cols[0]
    else:
        cols = OxmlElement("w:cols")
        section._sectPr.append(cols)
    cols.set(qn("w:num"), str(count))
    cols.set(qn("w:space"), str(space))
    cols.set(qn("w:equalWidth"), "1")


def set_run_font(run, size=9, bold=False, italic=False):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic


def add_body_paragraph(document, text, style=None):
    paragraph = document.add_paragraph(style=style)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.first_line_indent = Inches(0.13)
    paragraph.paragraph_format.space_after = Pt(3)
    paragraph.paragraph_format.line_spacing = 1.0
    run = paragraph.add_run(text)
    set_run_font(run, 9)
    return paragraph


def build_document():
    document = Document()
    first = document.sections[0]
    first.page_width = Inches(8.27)
    first.page_height = Inches(11.69)
    first.top_margin = Inches(0.72)
    first.bottom_margin = Inches(0.68)
    first.left_margin = Inches(0.68)
    first.right_margin = Inches(0.68)
    set_columns(first, count=1)

    normal = document.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(9)
    normal.paragraph_format.space_after = Pt(3)
    normal.paragraph_format.line_spacing = 1.0

    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_before = Pt(4)
    title.paragraph_format.space_after = Pt(10)
    set_run_font(title.add_run(TITLE), size=22, bold=True)

    for line in AUTHOR_LINES:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(1)
        set_run_font(paragraph.add_run(line), size=9, italic="[" in line)

    body_section = document.add_section(WD_SECTION.CONTINUOUS)
    body_section.page_width = Inches(8.27)
    body_section.page_height = Inches(11.69)
    body_section.top_margin = Inches(0.72)
    body_section.bottom_margin = Inches(0.68)
    body_section.left_margin = Inches(0.68)
    body_section.right_margin = Inches(0.68)
    set_columns(body_section, count=2, space=360)

    abstract_heading = document.add_paragraph()
    abstract_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    abstract_heading.paragraph_format.space_before = Pt(3)
    abstract_heading.paragraph_format.space_after = Pt(2)
    set_run_font(abstract_heading.add_run("Abstract"), size=9, bold=True, italic=True)
    abstract = document.add_paragraph()
    abstract.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    abstract.paragraph_format.space_after = Pt(5)
    abstract.paragraph_format.line_spacing = 1.0
    set_run_font(abstract.add_run(ABSTRACT), size=9)

    keywords = document.add_paragraph()
    keywords.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    keywords.paragraph_format.space_after = Pt(7)
    set_run_font(keywords.add_run("Index Terms- "), size=9, bold=True, italic=True)
    set_run_font(keywords.add_run(KEYWORDS + "."), size=9, italic=True)

    for heading, paragraphs in SECTIONS:
        h = document.add_paragraph()
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        h.paragraph_format.keep_with_next = True
        h.paragraph_format.space_before = Pt(5)
        h.paragraph_format.space_after = Pt(3)
        set_run_font(h.add_run(heading), size=9, bold=True)
        for text in paragraphs:
            add_body_paragraph(document, text)
        if heading == "V. PRELIMINARY RESULTS":
            caption = document.add_paragraph()
            caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            caption.paragraph_format.space_before = Pt(2)
            caption.paragraph_format.space_after = Pt(3)
            set_run_font(caption.add_run("TABLE I. EXPLORATORY RESULTS ON THE BUNDLED DEMONSTRATION DATA"), size=8, bold=True)

            table = document.add_table(rows=1, cols=4)
            table.autofit = False
            widths = [Inches(1.05), Inches(0.55), Inches(0.62), Inches(0.62)]
            headers = ["Model", "RMSE", "sMAPE (%)", "WAPE (%)"]
            header_cells = table.rows[0].cells
            for index, cell in enumerate(header_cells):
                cell.width = widths[index]
                cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                set_cell_shading(cell, "DDE5DB")
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                set_run_font(cell.paragraphs[0].add_run(headers[index]), size=7, bold=True)
            set_repeat_table_header(table.rows[0])

            data = [
                ("ARIMA", "1.22", "3.66", "3.35"),
                ("Prophet*", "1.22", "3.66", "3.35"),
                ("Lag-7 baseline", "1.22", "3.66", "3.35"),
                ("XGBoost", "1.78", "4.28", "4.19"),
                ("LightGBM", "13.51", "38.23", "36.84"),
            ]
            for row_data in data:
                cells = table.add_row().cells
                for index, value in enumerate(row_data):
                    cells[index].width = widths[index]
                    cells[index].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    cells[index].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT if index == 0 else WD_ALIGN_PARAGRAPH.CENTER
                    set_run_font(cells[index].paragraphs[0].add_run(value), size=7)

            footnote = document.add_paragraph()
            footnote.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            footnote.paragraph_format.space_before = Pt(2)
            footnote.paragraph_format.space_after = Pt(4)
            set_run_font(footnote.add_run("*Prophet did not fit: the training history was below the configured minimum, so the benchmark used the lag-7 fallback. Values are exploratory, not independently validated."), size=7, italic=True)

            public_caption = document.add_paragraph()
            public_caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            public_caption.paragraph_format.space_before = Pt(3)
            public_caption.paragraph_format.space_after = Pt(3)
            set_run_font(public_caption.add_run("TABLE II. SEVEN-FOLD ROLLING-ORIGIN RESULTS ON UCI ONLINE RETAIL II"), size=8, bold=True)

            public_table = document.add_table(rows=1, cols=6)
            public_table.autofit = False
            public_widths = [Inches(0.88), Inches(0.42), Inches(0.50), Inches(0.50), Inches(0.50), Inches(0.50)]
            public_headers = ["Model", "Folds", "RMSE mean", "RMSE std", "WAPE mean", "WAPE std"]
            for index, cell in enumerate(public_table.rows[0].cells):
                cell.width = public_widths[index]
                set_cell_shading(cell, "DDE5DB")
                cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
                set_run_font(cell.paragraphs[0].add_run(public_headers[index]), size=6.5, bold=True)
            set_repeat_table_header(public_table.rows[0])

            public_data = [
                ("LightGBM", "7", "279.58", "174.40", "121.42", "21.56"),
                ("ARIMA", "7", "303.62", "223.09", "146.03", "41.88"),
                ("Prophet", "7", "349.39", "191.58", "154.71", "55.30"),
                ("Lag-7", "7", "457.03", "243.41", "159.05", "76.53"),
                ("XGBoost", "7", "424.03", "239.26", "180.12", "128.68"),
            ]
            for row_data in public_data:
                cells = public_table.add_row().cells
                for index, value in enumerate(row_data):
                    cells[index].width = public_widths[index]
                    cells[index].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    cells[index].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.LEFT if index == 0 else WD_ALIGN_PARAGRAPH.CENTER
                    set_run_font(cells[index].paragraphs[0].add_run(value), size=6.5)

            public_footnote = document.add_paragraph()
            public_footnote.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            public_footnote.paragraph_format.space_before = Pt(2)
            public_footnote.paragraph_format.space_after = Pt(4)
            set_run_font(public_footnote.add_run("UK positive, non-cancelled quantities from 180 calendar days; 60/14/14 rolling-origin folds; mean and standard deviation across seven folds."), size=7, italic=True)

            figure_caption = document.add_paragraph()
            figure_caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            figure_caption.paragraph_format.space_before = Pt(4)
            figure_caption.paragraph_format.space_after = Pt(2)
            set_run_font(figure_caption.add_run("Fig. 2. KiranaAI prototype dashboard showing seven-day demand and traffic-light alert summary."), size=8, italic=True)

            figure_paragraph = document.add_paragraph()
            figure_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            figure_paragraph.paragraph_format.space_after = Pt(4)
            figure_paragraph.add_run().add_picture("KiranaAI_Dashboard_Forecast.png", width=Inches(3.25))

    references_heading = document.add_paragraph()
    references_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    references_heading.paragraph_format.space_before = Pt(5)
    references_heading.paragraph_format.space_after = Pt(3)
    set_run_font(references_heading.add_run("REFERENCES"), size=9, bold=True)

    for reference in REFERENCES:
        paragraph = document.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
        paragraph.paragraph_format.left_indent = Inches(0.14)
        paragraph.paragraph_format.first_line_indent = Inches(-0.14)
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.paragraph_format.line_spacing = 1.0
        set_run_font(paragraph.add_run(reference), size=7.5)

    for section in document.sections:
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_run_font(footer.add_run("Draft for author review  |  Page "), size=8, italic=True)
        set_page_number(footer)

    document.core_properties.title = TITLE
    document.core_properties.subject = "IEEE-style conference manuscript draft for the KiranaAI prototype"
    document.core_properties.author = "[Author Name(s)]"
    document.core_properties.keywords = "KiranaAI, retail forecasting, inventory, prototype"
    document.save(OUTPUT)
    print(OUTPUT)


if __name__ == "__main__":
    build_document()
