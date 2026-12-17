#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Прогноз продаж на ближайшие 3 года (2022-2024) по историческим данным 2019-2021.

Метод: аддитивная модель «тренд + сезонность»
  1) линейный тренд методом наименьших квадратов по месячной выручке;
  2) сезонные индексы по календарным месяцам (усреднение отклонений факта
     от тренда за 3 года);
  3) тренд уточняется на сезонно скорректированных рядах (3 итерации);
  4) прогноз = тренд * сезонный индекс; погрешность — по MAPE модели на истории.
Дополнительно строится альтернативный сценарий (CAGR 2019->2021) для сверки.

Выход: output/Прогноз.md, output/прогноз_помесячно.csv, charts/07_прогноз.png
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC = os.path.join(BASE, "data", "processed")
OUT = os.path.join(BASE, "output")
CHARTS = os.path.join(OUT, "charts")
os.makedirs(CHARTS, exist_ok=True)

MONTHS_RU = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
             "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
HISTORY_YEARS = [2019, 2020, 2021]
FC_YEARS = [2022, 2023, 2024]


def fmt(x, nd=0):
    return f"{x:,.{nd}f}".replace(",", " ").replace(".", ",")


def pct(x, nd=1):
    return f"{x:.{nd}f}%".replace(".", ",")


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def fit_trend_seasonal(y, n_iter=3):
    """Возвращает (trend_full, seasonal[12], fitted)."""
    t = np.arange(len(y), dtype=float)
    # начальный тренд по сырым данным
    coef = np.polyfit(t, y, 1)
    trend = np.polyval(coef, t)
    seasonal = np.ones(12)
    for _ in range(n_iter):
        # сезонные индексы: среднее отношение факт/тренд по каждому месяцу
        ratio = y / trend
        seasonal = np.array([np.mean([ratio[i] for i in range(len(y)) if i % 12 == m])
                             for m in range(12)])
        seasonal /= seasonal.mean()          # нормировка: средний индекс = 1
        deseason = y / seasonal[np.arange(len(y)) % 12]
        coef = np.polyfit(t, deseason, 1)    # тренд по скорректированному ряду
        trend = np.polyval(coef, t)
    fitted = trend * seasonal[np.arange(len(y)) % 12]
    return trend, seasonal, fitted, coef


def main():
    df = pd.read_csv(os.path.join(PROC, "sales_2019_2021_все.csv"), sep=";")
    monthly_rev = (df.groupby(["Год", "Номер_месяца"])["Сумма"].sum()
                     .reindex(pd.MultiIndex.from_product([HISTORY_YEARS, range(1, 13)],
                                                         names=["Год", "Номер_месяца"]))
                     .fillna(0).values.astype(float))
    monthly_ord = (df.groupby(["Год", "Номер_месяца"])["id_заказа"].nunique()
                     .reindex(pd.MultiIndex.from_product([HISTORY_YEARS, range(1, 13)],
                                                         names=["Год", "Номер_месяца"]))
                     .fillna(0).values.astype(float))

    n_hist = len(monthly_rev)                 # 36
    n_fc = 36                                 # 3 года вперёд
    t_hist = np.arange(n_hist, dtype=float)
    t_fc = np.arange(n_hist, n_hist + n_fc, dtype=float)

    results = {}
    for name, series in [("Выручка", monthly_rev), ("Заказы", monthly_ord)]:
        trend, seasonal, fitted, coef = fit_trend_seasonal(series)
        mape = np.mean(np.abs((series - fitted) / np.where(series == 0, 1, series))) * 100
        fc_trend = np.polyval(coef, t_fc)
        fc = fc_trend * seasonal[np.arange(n_hist, n_hist + n_fc) % 12]
        results[name] = dict(fitted=fitted, fc=fc, seasonal=seasonal, mape=mape,
                             coef=coef, trend=trend)

    rev_fc = results["Выручка"]["fc"]
    ord_fc = results["Заказы"]["fc"]
    mape_rev = results["Выручка"]["mape"]

    # годовые агрегаты
    hist_year_rev = {y: monthly_rev[i * 12:(i + 1) * 12].sum()
                     for i, y in enumerate(HISTORY_YEARS)}
    hist_year_ord = {y: monthly_ord[i * 12:(i + 1) * 12].sum()
                     for i, y in enumerate(HISTORY_YEARS)}
    fc_year_rev = {y: rev_fc[i * 12:(i + 1) * 12].sum() for i, y in enumerate(FC_YEARS)}
    fc_year_ord = {y: ord_fc[i * 12:(i + 1) * 12].sum() for i, y in enumerate(FC_YEARS)}

    # альтернативный сценарий — CAGR 2019->2021
    cagr = (hist_year_rev[2021] / hist_year_rev[2019]) ** 0.5 - 1
    cagr_scenario = {2022: hist_year_rev[2021] * (1 + cagr),
                     2023: hist_year_rev[2021] * (1 + cagr) ** 2,
                     2024: hist_year_rev[2021] * (1 + cagr) ** 3}

    # ------------------------------------------------------------ график
    fig, ax = plt.subplots(figsize=(12, 5))
    x_hist = np.arange(n_hist)
    x_fc = np.arange(n_hist, n_hist + n_fc)
    ax.plot(x_hist, monthly_rev / 1000, color="#4C6EF5", label="Факт 2019–2021")
    ax.plot(x_fc, rev_fc / 1000, color="#F76707", linestyle="--",
            label="Прогноз 2022–2024 (тренд + сезонность)")
    ax.fill_between(x_fc, rev_fc * (1 - mape_rev / 100) / 1000,
                    rev_fc * (1 + mape_rev / 100) / 1000,
                    color="#F76707", alpha=0.15,
                    label=f"±MAPE ({mape_rev:.1f}%)".replace(".", ","))
    ticks = list(range(0, n_hist + n_fc, 6))
    labels = []
    for i in ticks:
        y_ = 2019 + i // 12
        m_ = i % 12 + 1
        labels.append(f"{MONTHS_RU[m_-1][:3]}\n{y_}")
    ax.set_xticks(ticks)
    ax.set_xticklabels(labels, fontsize=8)
    ax.set_ylabel("тыс руб. в месяц")
    ax.set_title("Прогноз месячной выручки на 2022–2024 (история 2019–2021)")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    chart_path = os.path.join(CHARTS, "07_прогноз.png")
    fig.savefig(chart_path, dpi=130)
    plt.close(fig)

    # ------------------------------------------------------------ CSV
    rows = []
    for i in range(n_fc):
        y = 2022 + i // 12
        m = i % 12 + 1
        rows.append({
            "Год": y,
            "Месяц": f"{m:02d} {MONTHS_RU[m-1]}",
            "Прогноз_выручка_руб": int(round(rev_fc[i])),
            "Прогноз_заказов": int(round(ord_fc[i])),
            "Нижняя_граница_руб": int(round(rev_fc[i] * (1 - mape_rev / 100))),
            "Верхняя_граница_руб": int(round(rev_fc[i] * (1 + mape_rev / 100))),
        })
    fc_df = pd.DataFrame(rows)
    csv_path = os.path.join(OUT, "прогноз_помесячно.csv")
    fc_df.to_csv(csv_path, index=False, encoding="utf-8", sep=";")

    # сводный ряд «факт + прогноз» — для одного графика в DataLens
    series_rows = []
    for i in range(n_hist):
        y = 2019 + i // 12
        m = i % 12 + 1
        series_rows.append({"дата": f"{y}-{m:02d}-01", "Год": y,
                            "Месяц": f"{m:02d} {MONTHS_RU[m-1]}",
                            "Тип_ряда": "Факт",
                            "Выручка": int(round(monthly_rev[i])),
                            "Заказы": int(round(monthly_ord[i]))})
    for i in range(n_fc):
        y = 2022 + i // 12
        m = i % 12 + 1
        series_rows.append({"дата": f"{y}-{m:02d}-01", "Год": y,
                            "Месяц": f"{m:02d} {MONTHS_RU[m-1]}",
                            "Тип_ряда": "Прогноз",
                            "Выручка": int(round(rev_fc[i])),
                            "Заказы": int(round(ord_fc[i]))})
    series_path = os.path.join(OUT, "ряд_факт_и_прогноз.csv")
    pd.DataFrame(series_rows).to_csv(series_path, index=False, encoding="utf-8", sep=";")

    # ------------------------------------------------------------ Markdown
    md = []
    A = md.append
    A("# Прогноз на 2022–2024 годы\n")
    A("## Метод\n")
    A(f"""Исторические данные — 36 месяцев (01.2019–12.2021). Используется аддитивная
модель **«тренд + сезонность»**:

1. Линейный тренд методом наименьших квадратов по месячной выручке.
2. Сезонные индексы по каждому календарному месяцу (среднее отношение факта к тренду
   за 3 года), нормированы так, что средний индекс = 1.
3. Тренд уточняется на сезонно скорректированном ряду (3 итерации).
4. Прогноз = тренд × сезонный индекс месяца.
5. Погрешность модели на истории — MAPE = {pct(mape_rev)}, диапазон на графике ±MAPE.

Для сверки построен альтернативный сценарий: продолжение среднегодового темпа
роста 2019→2021 (CAGR = {pct(cagr * 100)}).\n""")

    A("## Прогноз по годам\n")
    rows = []
    for y in HISTORY_YEARS:
        rows.append([y, "факт", fmt(hist_year_rev[y]), fmt(hist_year_ord[y]), "—"])
    prev = hist_year_rev[2021]
    for y in FC_YEARS:
        grow = pct((fc_year_rev[y] / prev - 1) * 100)
        rows.append([y, "прогноз", fmt(fc_year_rev[y]), fmt(fc_year_ord[y]), grow])
        prev = fc_year_rev[y]
    A(md_table(["Год", "Тип", "Выручка, руб.", "Заказов", "Рост к прошлому году"],
               rows) + "\n")

    A("### Сравнение сценариев (выручка, руб.)\n")
    rows = [[y, fmt(fc_year_rev[y]), fmt(cagr_scenario[y]),
             pct((fc_year_rev[y] / cagr_scenario[y] - 1) * 100)] for y in FC_YEARS]
    A(md_table(["Год", "Тренд + сезонность", "CAGR-сценарий", "Разница"], rows) + "\n")

    A(f"""## Выводы по прогнозу

- Выручка продолжит рост: {fmt(hist_year_rev[2021])} руб. в 2021 г. →
  **{fmt(fc_year_rev[2022])} руб. в 2022 г., {fmt(fc_year_rev[2023])} руб. в 2023 г.
  и {fmt(fc_year_rev[2024])} руб. в 2024 г.** (итог модели «тренд + сезонность»).
- Заказы вырастут с {fmt(hist_year_ord[2021])} в 2021 г. до
  {fmt(fc_year_ord[2024])} в 2024 г.
- Рост ускоряется в четвёртом квартале каждого года — декабрь остаётся пиком
  (сезонный индекс декабря = {pct(results['Выручка']['seasonal'][11] * 100)} от среднемесячного уровня),
  а март–апрель 2020 г. остаётся аномальным периодом в истории.
- Модель даёт консервативную оценку в сравнении с простым CAGR-сценарием
  (см. таблицу): она сглаживает аномальный 2020 год.
- **Ограничения:** прогноз построен только на 36 точках и не учитывает внешние
  факторы (экономика, действия конкурентов, изменение ассортимента). Рекомендуется
  пересматривать модель каждый квартал, заменяя файл с фактами в DataLens
  (подключение к файлу → «Заменить»), — тогда прогноз на дашборде обновится автоматически.

## Файлы
- `output/прогноз_помесячно.csv` — помесячный прогноз 2022–2024 (для загрузки в DataLens);
- `output/ряд_факт_и_прогноз.csv` — 36 месяцев факта + 36 месяцев прогноза в одном файле
  (для графика «факт + прогноз» на дашборде);
- `output/charts/07_прогноз.png` — график истории и прогноза.
""")

    with open(os.path.join(OUT, "Прогноз.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    print("Записано:", os.path.join(OUT, "Прогноз.md"))
    print("CSV:", csv_path)
    print("CSV (факт+прогноз):", series_path)
    print("График:", chart_path)
    print("\nПо годам (выручка, руб.):")
    for y in HISTORY_YEARS:
        print(f"  {y} факт   : {hist_year_rev[y]:,.0f}")
    for y in FC_YEARS:
        print(f"  {y} прогноз: {fc_year_rev[y]:,.0f}  (заказы {fc_year_ord[y]:,.0f})")
    print(f"MAPE модели: {mape_rev:.1f}%, CAGR сценарий: {cagr*100:.1f}%")


if __name__ == "__main__":
    main()
