"""Build the Word version of the hybrid gap-filling documentation.

Run after hybrid_fill_experiment.py, check_triday_leak.py, check_straight_runs.py and
build_report.py:
    venv/Scripts/python docs/hybrid_fill/build_docx.py
"""
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


R = load("results.json")
LEAK = load("triday_leak_check.json")
STRAIGHT = load("straight_runs.json")
T = R["targets"]
HORIZONS = {"daily": "Daily", "triday": "Tri-day"}
FINAL = "hybrid_level"  # the final model; saved as final_model.joblib

doc = Document()
page = doc.sections[0]
page.page_width, page.page_height = Inches(8.5), Inches(11)
page.left_margin = page.right_margin = page.top_margin = page.bottom_margin = Inches(1)
for name, size in (("Normal", 11), ("Title", 22), ("Heading 1", 15), ("Heading 2", 12.5)):
    style = doc.styles[name]
    style.font.name = "Calibri"
    style.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Calibri")
    style.font.size = Pt(size)
    if name != "Normal":
        style.font.color.rgb = RGBColor(0x14, 0x4F, 0x44)

H1, P = lambda t: doc.add_heading(t, 1), doc.add_paragraph
H2 = lambda t: doc.add_heading(t, 2)


def bullets(items, style="List Bullet"):
    for item in items:
        doc.add_paragraph(item, style=style)


def shade(cell, colour):
    fill = OxmlElement("w:shd")
    fill.set(qn("w:val"), "clear")
    fill.set(qn("w:fill"), colour)
    cell._tc.get_or_add_tcPr().append(fill)


def table(head, rows, widths):
    t = doc.add_table(rows=1, cols=len(head), style="Table Grid")
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, values in enumerate([head] + rows):
        row = t.rows[0] if i == 0 else t.add_row()
        no_split = OxmlElement("w:cantSplit")
        row._tr.get_or_add_trPr().append(no_split)
        if i == 0:  # repeat the header if the table crosses a page
            row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for cell, value, width in zip(row.cells, values, widths):
            cell.width = Inches(width)
            cell.text = str(value)
            for run in cell.paragraphs[0].runs:
                run.font.size = Pt(9.5)
                run.bold = i == 0
            cell.paragraphs[0].paragraph_format.space_after = 0
            if i == 0:
                shade(cell, "E3EEEB")
    P("")


def figure(file, caption):
    doc.add_picture(str(HERE / "figures" / file), width=Inches(6.5))
    doc.paragraphs[-1].paragraph_format.keep_with_next = True
    note = P(caption)
    note.runs[0].italic = True
    note.runs[0].font.size = Pt(9.5)


def M(horizon, run=FINAL):
    """Test metrics of one run."""
    return T[horizon]["runs"][run]["metrics"]


def passed(m):
    return sum(m["passes"].values())


def metric_row(horizon, label, m):
    return [HORIZONS[horizon], label, f"{m['mae']:.2f} ({m['mae_pct'] * 100:.2f}%)",
            f"{m['rmse_pct'] * 100:.2f}%", f"{m['mape'] * 100:.2f}%", f"{m['r2']:.3f}",
            f"{'Passed' if passed(m) == 4 else 'Failed'} {passed(m)}/4"]


METRIC_HEAD = ["Horizon", "Setup", "MAE in eggs (% of mean)", "RMSE %", "MAPE", "R²", "Result"]
METRIC_WIDTHS = [0.75, 1.6, 1.2, 0.7, 0.7, 0.6, 0.95]


def metrics_table(runs):
    table(METRIC_HEAD, [metric_row(h, label, M(h, run))
                        for h in HORIZONS for run, label in runs], METRIC_WIDTHS)


def summary_of(horizon):
    m = M(horizon)
    return (f"MAE {m['mae_pct'] * 100:.2f}%, RMSE {m['rmse_pct'] * 100:.2f}%, "
            f"MAPE {m['mape'] * 100:.2f}% and R² {m['r2']:.3f}")


def compare(horizon, run):
    """'12.42 eggs against 12.35' for the final model and another run."""
    return f"{M(horizon)['mae']:.2f} eggs against {M(horizon, run)['mae']:.2f}"


def importance(horizon, run, feature):
    return f"{T[horizon]['runs'][run]['importances'][feature]:.3f}"


ALL_PASS = all(passed(M(h)) == 4 for h in HORIZONS)
if not ALL_PASS:
    # The text below states that the final model passes. Never publish it if it does not.
    raise SystemExit("The final model misses a threshold: update the report text before building it.")

REAL_DAYS = R["real_rows"]
FILLED_DAYS = T["daily"]["filled_days"]
TOTAL_DAYS = REAL_DAYS + FILLED_DAYS
SHARE = f"{FILLED_DAYS / TOTAL_DAYS * 100:.1f}%"
TEST_ROWS = {h: len(T[h]["test"]) for h in HORIZONS}
ROWS = {h: {run: T[h]["runs"][run]["n_train"] for run in ("real_level", FINAL)} for h in HORIZONS}
SYNTHETIC = {h: T[h]["synthetic_training_rows"] for h in HORIZONS}

doc.add_heading("Hybrid Gap Filling", 0)
P("ItikCare egg-yield forecasting. Final model, training parameters and test results.")
status = P("Status: adopted. The ItikCare system trains with this method (setting FORECAST_GAP_FILL), "
           "adviser-approved, recorded 2026-11-28. No synthetic rows are stored in the database.")
status.runs[0].bold = True

H1("1. Summary")
bullets([
    f"The panel asked for a daily dataset without gaps. Three of the four gaps ({FILLED_DAYS} days) were filled "
    "with a hybrid method.",
    "The final model, a Random Forest trained on real and filled days, passes all four forecasting thresholds "
    "for daily and tri-day yield.",
    f"Compared with real data only, its mean absolute error is {compare('daily', 'real_level')} for daily yield "
    f"and {compare('triday', 'real_level')} for tri-day yield.",
    "The simple rule \"same as yesterday\" is more accurate than both models.",
    "One gap stays empty because the flock was replaced during it.",
    "Open item: some egg counts in the source data form straight lines and should be checked against farm "
    "records (section 10).",
])
metrics_table([("real_level", "Real data only"), (FINAL, "Final model (hybrid)")])

H1("2. What changed")
table(["Item", "Before (real data only)", "After (final model)"], [
    ["Days in the dataset", f"{REAL_DAYS} observed",
     f"{TOTAL_DAYS} ({REAL_DAYS} observed + {FILLED_DAYS} synthetic, {SHARE})"],
    ["Continuous segments", "5 caging periods", "2 series, one per flock generation"],
    ["Daily training / test rows", f"{ROWS['daily']['real_level']} / {TEST_ROWS['daily']}",
     f"{ROWS['daily'][FINAL]} / {TEST_ROWS['daily']} ({SYNTHETIC['daily']} training rows are synthetic)"],
    ["Tri-day training / test rows", f"{ROWS['triday']['real_level']} / {TEST_ROWS['triday']}",
     f"{ROWS['triday'][FINAL]} / {TEST_ROWS['triday']} ({SYNTHETIC['triday']} training rows are synthetic)"],
    ["Model inputs and target", "5 daily inputs, lag1 and roll3; egg yield", "Unchanged"],
], [1.8, 2.0, 2.7])
P("In the final training data, 9 real days at the start of periods 2, 4 and 5 gain a 3-day history. Rows right "
  "after a test period are removed because their history would come from test days. For tri-day yield, rows "
  "whose 3-day total includes a test day are removed too.")
table(["Gap", "Empty dates", "Days", "Action"], [
    ["1", "2024-06-18 to 2024-08-03", "47", "Filled"],
    ["2", "2024-10-29 to 2025-02-08", "103", "Left empty. The old flock was retired and a younger flock brought in."],
    ["3", "2025-07-09 to 2025-08-19", "42", "Filled"],
    ["4", "2025-10-30 to 2026-02-09", "103", "Filled"],
], [0.5, 1.9, 0.6, 3.5])

H1("3. The filled dataset")
figure("fig1_observed_and_filled.png",
       "Figure 1. Observed (black) and filled (orange) values. The blank stretch is gap 2. Where an orange "
       "line starts away from the last black point, it begins from the last training value instead of a test value.")
P("Filled values vary less than real ones, most clearly for humidity (standard deviation 7.4 observed, 2.9 filled). "
  "Filling makes the series continuous, but it does not recover the fluctuations that happened on those days.")

H1("4. Fill method")
table(["Columns", "Method", "How it works"], [
    ["Egg yield, flock size, flock age, feed intake", "Linear interpolation",
     "A straight line from the last usable day before the gap to the first real day after it. "
     "Egg yield, flock size and age are rounded to whole numbers."],
    ["Temperature, humidity", "Iterative imputer with Extra Trees",
     "Estimates each from the trend (days since the first record), the day of the year, and the other "
     "weather value. Rounded to one decimal."],
], [1.7, 1.4, 3.4])
P("The system fills only between two caging periods of the same flock, never across a flock replacement, and "
  "never a gap longer than 120 days. A flock that is still on free range is not filled, because there is no day "
  "after the gap yet.")
H2("Imputer settings")
table(["Setting", "Value"], [
    ["Imputer", "scikit-learn IterativeImputer, max_iter=10, random_state=42"],
    ["Estimator", "ExtraTreesRegressor(n_estimators=100, random_state=42)"],
    ["Inputs", "trend, day_of_year, temperature_c, humidity_pct"],
    ["Other settings", "scikit-learn defaults (initial fill: mean)"],
    ["Iterations run", "10, the maximum. The imputer may not have fully converged."],
], [1.6, 4.9])
H2("Keeping test data out of training")
P("Data leakage happens when information from the test days reaches training. Here the test days are the "
  "last 15% of each caging period, right next to the gaps.")
bullets([
    "Split the real data into training and test days first.",
    "Start each straight line from the last training day's values, placed at the end of the period.",
    "Fit the weather imputer without any test-window day.",
    "Keep filled rows out of the test set. Score only on real days.",
    "Remove training rows whose history or 3-day total includes a test day.",
], "List Number")
P("The line still ends at the first real day after the gap, which is later in time than the test days.")

H1("5. Training and parameters")
P("Training uses the system's own code: forecasting/pipeline.py for the model and forecasting/gapfill.py for the "
  "filled training rows. Daily and tri-day yield have separate models, saved together in "
  "docs/hybrid_fill/final_model.joblib.")
table(["Step", "Detail"], [
    ["History features", "lag1 (yesterday's yield) and roll3 (mean of the previous 3 days), inside each continuous segment"],
    ["Split", "By date within each caging period: first 85% training, last 15% testing"],
    ["Estimator", "Median SimpleImputer, then StandardScaler, then RandomForestRegressor"],
    ["Tuning", "RandomizedSearchCV: 120 candidates, 4 time-ordered folds inside the training data, "
               "scored by mean absolute error, seed 42"],
], [1.6, 4.9])
H2("Parameters searched and chosen")
names = {"rf__n_estimators": "n_estimators (number of trees)", "rf__max_depth": "max_depth (tree depth)",
         "rf__min_samples_leaf": "min_samples_leaf (rows in a final leaf)",
         "rf__min_samples_split": "min_samples_split (rows needed to split)",
         "rf__max_features": "max_features (inputs tried per split)"}
space = R["settings"]["search_space"]
table(["Parameter", "Values searched", "Daily real", "Daily final", "Tri-day real", "Tri-day final"], [
    [label, ", ".join(str(v) for v in space[key])]
    + [str(T[h]["runs"][run]["best_params"][key]) for h in HORIZONS for run in ("real_level", FINAL)]
    for key, label in names.items()
], [1.7, 1.6, 0.8, 0.8, 0.8, 0.8])

H1("6. Results")
P(f"Daily yield is scored on {TEST_ROWS['daily']} real test days and tri-day yield on "
  f"{TEST_ROWS['triday']}. Thresholds: MAE at most 8%, RMSE at most 10%, MAPE at most 15%, R² at least 0.75.")
metrics_table([("real_level", "Real data only"), (FINAL, "Final model (hybrid)"),
               ("persistence", "Same as yesterday (no model)")])
figure("fig2_metrics_daily.png", "Figure 2. Daily yield metrics against the thresholds.")
figure("fig3_metrics_triday.png", "Figure 3. Tri-day yield metrics against the thresholds.")
figure("fig4_predictions_daily.png", "Figure 4. Daily yield: actual and predicted on test days.")
figure("fig5_predictions_triday.png", "Figure 5. Tri-day yield: actual and predicted on test days.")

H1("7. Feature importance")
figure("fig6_feature_importance.png", "Figure 6. Random Forest feature importance, real data only and final model.")
LABELS = {"lag1": "Yesterday's yield (lag1)", "roll3": "3-day average (roll3)", "flock_size": "Flock size",
          "flock_age_weeks": "Flock age", "feed_intake_kg": "Feed intake", "temperature_c": "Temperature",
          "humidity_pct": "Humidity"}
table(["Input", "Daily real", "Daily final", "Tri-day real", "Tri-day final"], [
    [LABELS[f]] + [importance(h, run, f) for h in HORIZONS for run in ("real_level", FINAL)]
    for f in T["daily"]["runs"][FINAL]["importances"]
], [2.1, 1.1, 1.1, 1.1, 1.1])


def ranking(horizon):
    return ", ".join(LABELS[f].split(" (")[0].lower() for f in T[horizon]["runs"][FINAL]["importances"])


P("The recommendations use the daily model's importances only. In order of importance, the final daily model "
  f"ranks: {ranking('daily')}. Compare this with the real-data column: where the order differs, the order of "
  "recommendations can differ too. The three prescriptive thresholds have not been re-tested.")
P("The tri-day importances change more than the daily ones. The recommendations do not read them.")

H1("8. Decisions on the tri-day items")
table(["Item", "Effect", "Team decision"], [
    ["Tri-day feature importance shifts",
     f"Not used by the recommendations. Tri-day passes {passed(M('triday'))}/4.", "Low priority. No change."],
    ["Tri-day overlap: training rows whose 3-day total includes a test day",
     "Removed from the final model. The real-data-only comparison still has it; measured below.",
     "Final model: fixed. Real-data comparison: disclosed."],
], [2.5, 2.5, 1.5])
H2("Measured effect of the overlap on the real-data model")
P(f"The overlapping training rows ({LEAK['real_level']['rows_removed']} in total) were removed and the "
  "real-data tri-day model retrained.")
table(METRIC_HEAD, [metric_row("triday", "Real data, as is", M("triday", "real_level")),
                    metric_row("triday", "Real data, overlap removed", LEAK["real_level"]["metrics"])],
      METRIC_WIDTHS)

H1("9. Other experiments")
figure("fig7_leakage.png", "Figure 7. Mean absolute error with and without leakage in the fill.")
P("When the straight lines started from the test days themselves, error appeared lower. That advantage comes from "
  "test information reaching training, so the leaked numbers are not valid.")
H2("Delta targeting (not adopted)")
P("Delta targeting predicts the change from yesterday and adds yesterday's value back. It lowers error, mostly "
  "toward the level of the \"same as yesterday\" rule, but changes the feature importance that the "
  "recommendations depend on, so it was not adopted.")
metrics_table([("real_delta", "Real data, delta"), ("hybrid_delta", "Hybrid fill, delta")])

H1("10. Limitations and open items")
H2("Straight-line egg counts in the source data (open)")
P(f"In ItikCareDataSet.csv, {STRAIGHT['days_in_runs']} of {STRAIGHT['total_days']} days sit in runs where egg yield "
  "changes by almost the same amount every day, while temperature and humidity still vary. This pattern usually "
  "comes from estimating or interpolating. The file alone cannot show whether these counts were recorded. "
  "Compare them with the farm's original records.")
table(["Dates", "Days", "Egg yield"], [
    [f"{run['from']} to {run['to']}", run["days"], f"{run['eggs_from']} to {run['eggs_to']}"]
    for run in STRAIGHT["runs"]
], [3, 1, 2])
split = STRAIGHT["targets"]
P(f"{split['daily']['straight_test_days']} of the {TEST_ROWS['daily']} daily test days fall in these runs. The "
  "same trained models are rescored on each group below. They were not retrained without these days.")
table(["MAE in eggs",
       f"Daily: straight ({split['daily']['straight_test_days']})",
       f"Daily: other ({split['daily']['other_test_days']})",
       f"Tri-day: straight ({split['triday']['straight_test_days']})",
       f"Tri-day: other ({split['triday']['other_test_days']})"], [
    [label] + [f"{split[h]['mae'][run][group]:.2f}" for h in HORIZONS for group in ("straight", "other")]
    for run, label in (("real_level", "Real data only"), (FINAL, "Final model"),
                       ("persistence", "Same as yesterday"))
], [1.7, 1.2, 1.2, 1.2, 1.2])
H2("Other limitations")
bullets([
    f"{FILLED_DAYS} of {TOTAL_DAYS} days ({SHARE}) are estimates, not farm records. They stay labelled and are "
    "never saved to the DailyLog table.",
    "Filled weather was not compared with recorded weather for those dates.",
    "\"Same as yesterday\" (3 × yesterday for tri-day) passes all thresholds and beats the models.",
    "The tuning folds inside the training data include synthetic rows.",
    "Results come from one chronological split and one random seed.",
    "Seasonality was not tested.",
    "These figures come from ItikCareDataSet.csv. The live system trains on each farm's database records, so "
    "its figures differ.",
])

H1("11. For the manuscript and defense")
H2("Suggested Chapter 3 text")
P("Gaps from non-monitoring periods within a flock generation were filled using linear interpolation for egg "
  "yield, flock size, flock age and feed intake, and an iterative imputer with an Extra Trees estimator, using "
  "trend and day of year, for temperature and humidity. The gap in which the flock was replaced was not filled. "
  "Filled values are synthetic estimates, used only for training. They were computed without test-window values, "
  "and training rows whose history or target included a test day were removed. Models were evaluated only on "
  "observed data.")
H2("Suggested Chapter 4 text (results and discussion)")
P(f"The final Random Forest model met all four acceptance thresholds. For daily egg yield it obtained "
  f"{summary_of('daily')} on {TEST_ROWS['daily']} observed test days. For tri-day yield it obtained "
  f"{summary_of('triday')} on {TEST_ROWS['triday']} test days.")
P(f"Gap filling did not by itself guarantee higher accuracy. Against the model trained on observed data only, "
  f"the mean absolute error was {compare('daily', 'real_level')} for daily yield and "
  f"{compare('triday', 'real_level')} for tri-day yield. A rule that repeats yesterday's yield had a lower error "
  f"than the final model: {M('daily', 'persistence')['mae']:.2f} eggs daily and "
  f"{M('triday', 'persistence')['mae']:.2f} eggs tri-day.")
P(f"In the daily model, yesterday's yield ({importance('daily', FINAL, 'lag1')}) and the 3-day average "
  f"({importance('daily', FINAL, 'roll3')}) were the most important inputs, so the forecast relies mainly on "
  "recent laying history. The remaining inputs contributed smaller shares.")
H2("Suggested Chapter 5 text (summary, conclusions and recommendations)")
P("Summary of findings")
bullets([
    f"Three of four gaps ({FILLED_DAYS} days) were filled for training; testing used observed days only.",
    f"Daily yield: {summary_of('daily')}. Tri-day yield: {summary_of('triday')}.",
])
P("Conclusions")
bullets([
    "A Random Forest trained with hybrid gap filling can forecast daily and tri-day egg yield within the "
    "study's four accuracy thresholds.",
    "The method gives a continuous training series within each flock generation, but it does not recover the "
    "day-to-day variation of the unobserved periods.",
    "Because repeating yesterday's yield was more accurate, the model's results should not be presented as "
    "better than this simple rule.",
])
P("Recommendations")
bullets([
    "Check the straight-line egg counts against the farm's original records.",
    "Keep logging daily, including outside caging periods where practical, so fewer days need to be estimated.",
    "Re-test the Concordance Rate, Prescriptive Effectiveness Rate and False Recommendation Rate with the "
    "final model's feature importances.",
    "Evaluate the model on more data, other time splits and seasons.",
])
P("Settle the straight-line check in section 10 before using this text.")
H2("Likely questions")
for question, answer in (
    ("Is the filled data real?", "No. It is labelled synthetic and used only to make the series continuous for training."),
    ("Why is one gap still there?", "It separates two different flocks. A line between them would describe ducks that did not exist."),
    ("Did filling improve the model?",
     f"Compare the errors: {compare('daily', 'real_level')} daily and {compare('triday', 'real_level')} tri-day. "
     "It was adopted to give a daily series without gaps while still passing every threshold."),
    ("Why use a model if yesterday's value is more accurate?", "Egg yield changes slowly, so yesterday is a strong "
     "predictor. The model also provides the feature importance that the recommendations use. The accuracy "
     "limitation remains and should be stated."),
):
    q = P(question)
    q.runs[0].bold = True
    q.paragraph_format.keep_with_next = True
    P(answer)

H1("12. Reproducing the results")
P("Run from the project root, in this order:")
for script in ("hybrid_fill_experiment", "check_triday_leak", "check_straight_runs", "build_report", "build_docx"):
    run = P("").add_run(f"venv/Scripts/python docs/hybrid_fill/{script}.py")
    run.font.name, run.font.size = "Consolas", Pt(9.5)
    doc.paragraphs[-1].paragraph_format.space_after = 0
V = R["versions"]
P(f"Built with scikit-learn {V['scikit-learn']}, pandas {V['pandas']}, NumPy {V['numpy']}. "
  "Source data: ItikCareDataSet.csv.")

# Page number in the footer.
footer = page.footer.paragraphs[0]
footer.alignment = 1
field = OxmlElement("w:fldSimple")
field.set(qn("w:instr"), "PAGE")
footer._p.append(field)

out = HERE / "Hybrid_Gap_Filling.docx"
doc.save(out)
print("saved", out)
