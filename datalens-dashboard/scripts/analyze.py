#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Вся аналитика по заданию. Читает data/processed/sales_2019_2021_все.csv,
считает требуемые метрики, строит графики и пишет output/Аналитика.md.
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC = os.path.join(BASE, "data", "processed")
OUT = os.path.join(BASE, "output")
CHARTS = os.path.join(OUT, "charts")
os.makedirs(CHARTS, exist_ok=True)

MONTHS_RU_SHORT = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
                   "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
YEARS = [2019, 2020, 2021]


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


def save(fig, name):
    path = os.path.join(CHARTS, name)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def main():
    df = pd.read_csv(os.path.join(PROC, "sales_2019_2021_все.csv"), sep=";")
    df["дата_заказа"] = pd.to_datetime(df["дата_заказа"])

    # агрегаты
    total_sum = df["Сумма"].sum()
    orders = df["id_заказа"].nunique()
    avg_check = total_sum / orders
    per_year = df.groupby("Год").agg(
        Сумма=("Сумма", "sum"),
        Заказы=("id_заказа", "nunique"),
        Позиции=("Сумма", "size"),
        Клиенты=("id_клиента", "nunique"),
    )
    per_year["Средний_чек"] = per_year["Сумма"] / per_year["Заказы"]

    md = []
    A = md.append

    A("# Аналитика продаж 2019–2021\n")
    A(f"Источник: `data/processed/sales_2019_2021_все.csv` "
      f"({fmt(len(df))} строк-позиций, {fmt(orders)} заказов, "
      f"{df['id_клиента'].nunique()} клиентов).\n")

    # ---------------------------------------------------------- 1. Общая сумма
    A("## 1. Общая потраченная сумма денег\n")
    A(f"**За три года покупатели потратили {fmt(total_sum)} руб.** "
      f"({fmt(orders)} заказов, средний чек {fmt(avg_check, 2)} руб.)\n")
    rows = []
    for y in YEARS:
        r = per_year.loc[y]
        rows.append([y, fmt(r["Сумма"]), pct(r["Сумма"] / total_sum * 100),
                     fmt(r["Заказы"]), fmt(r["Позиции"]), fmt(r["Клиенты"]),
                     fmt(r["Средний_чек"], 2)])
    rows.append(["**Итого**", f"**{fmt(total_sum)}**", "100,0%",
                 f"**{fmt(orders)}**", f"**{fmt(len(df))}**",
                 f"**{df['id_клиента'].nunique()}**", f"**{fmt(avg_check, 2)}**"])
    A(md_table(["Год", "Сумма трат, руб.", "Доля", "Заказов", "Позиций",
                "Клиентов", "Средний чек, руб."], rows) + "\n")

    # ---------------------------------------------------------- 2. Категории
    A("## 2. Траты по категориям (упорядочены по сумме)\n")
    cat = (df.groupby("Категория").agg(Сумма=("Сумма", "sum"),
                                        Позиции=("Сумма", "size"),
                                        Заказы=("id_заказа", "nunique"))
             .sort_values("Сумма", ascending=False).reset_index())
    cat["Доля"] = cat["Сумма"] / total_sum * 100

    rows = [[i + 1, r["Категория"], fmt(r["Сумма"]), pct(r["Доля"]),
             fmt(r["Позиции"]), fmt(r["Заказы"])] for i, r in cat.iterrows()]
    A(md_table(["№", "Категория", "Сумма, руб.", "Доля трат", "Позиций",
                "Заказов с категорией"], rows) + "\n")

    # сводка по годам
    piv = df.pivot_table(index="Категория", columns="Год", values="Сумма",
                         aggfunc="sum").loc[cat["Категория"]]
    piv["Итого"] = piv.sum(axis=1)
    rows = [[idx] + [fmt(v) for v in r] for idx, r in piv.iterrows()]
    A("**Суммы по категориям и годам, руб.**\n")
    A(md_table(["Категория"] + [str(y) for y in YEARS] + ["Итого"], rows) + "\n")

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(cat["Категория"][::-1], cat["Сумма"][::-1] / 1e6, color="#4C6EF5")
    ax.set_xlabel("млн руб.")
    ax.set_title("Траты по категориям, 2019–2021 (по убыванию)")
    for i, v in enumerate(cat["Сумма"][::-1] / 1e6):
        ax.text(v + 0.05, i, f"{v:.2f}", va="center", fontsize=8)
    p1 = save(fig, "01_категории.png")

    # ---------------------------------------------------------- 3. По месяцам
    A("## 3. Динамика трат по месяцам\n")
    A("Столбец `Месяц` имеет вид **«01 Январь», «02 Февраль» … «12 Декабрь»** — "
      "ноль в начале обеспечивает корректную сортировку (в лексикографическом "
      "порядке месяцы идут в правильной последовательности).\n")
    month_order = [f"{m:02d} {MONTHS_RU_SHORT[m-1]}" for m in range(1, 13)]
    mon = (df.pivot_table(index="Месяц", columns="Год", values="Сумма", aggfunc="sum")
             .reindex(month_order).fillna(0))
    mon["Итого"] = mon.sum(axis=1)

    rows = [[idx] + [fmt(v) for v in r] for idx, r in mon.iterrows()]
    A(md_table(["Месяц"] + [str(y) for y in YEARS] + ["Итого"], rows) + "\n")

    fig, ax = plt.subplots(figsize=(11, 5))
    x = range(12)
    for y, c in zip(YEARS, ["#ADB5BD", "#4C6EF5", "#F76707"]):
        ax.plot(x, mon[y] / 1000, marker="o", label=str(y), color=c)
    ax.set_xticks(list(x))
    ax.set_xticklabels([m.split()[1] for m in month_order], rotation=45)
    ax.set_ylabel("тыс руб.")
    ax.set_title("Динамика трат по месяцам, 2019–2021")
    ax.legend()
    ax.grid(alpha=0.3)
    p3 = save(fig, "03_помесяц.png")

    # ---------------------------------------------------------- 4. Доп. метрики
    A("## 4. Дополнительные метрики на дашборд\n")

    A("### а) Количество покупок в разрезе месяца (в среднем за месяц)\n")
    rows = []
    for y in YEARS:
        n_orders = int(per_year.loc[y, "Заказы"])
        monthly = (df[df["Год"] == y].groupby("Месяц")["id_заказа"].nunique()
                   .reindex(month_order).fillna(0))
        rows.append([y, fmt(n_orders), fmt(n_orders / 12, 1),
                     fmt(monthly.min()), monthly.idxmin(),
                     fmt(monthly.max()), monthly.idxmax()])
    rows.append(["Все годы", fmt(orders), fmt(orders / 36, 1), "—", "—", "—", "—"])
    A(md_table(["Год", "Покупок за год", "В среднем за месяц", "Минимум",
                "Месяц минимума", "Максимум", "Месяц максимума"], rows) + "\n")

    A("### б) Категории покупок по популярности\n")
    pop = (df.groupby("Категория").agg(Штук=("Количество", "sum"),
                                        Заказов=("id_заказа", "nunique"),
                                        Сумма=("Сумма", "sum"))
             .sort_values("Заказов", ascending=False).reset_index())
    pop["Доля_заказов"] = pop["Заказов"] / orders * 100
    rows = [[i + 1, r["Категория"], fmt(r["Штук"]), fmt(r["Заказов"]),
             pct(r["Доля_заказов"]), fmt(r["Сумма"])] for i, r in pop.iterrows()]
    A(md_table(["№", "Категория", "Продано, шт.", "Заказов с категорией",
                "Доля заказов", "Выручка, руб."], rows) + "\n")

    A("### в) Средний чек по товарам и клиентам\n")
    A("Средний чек по клиенту = сумма его заказов / количество его заказов "
      "(настоящий чек). По товару приведены две метрики: средний чек заказа, "
      "в состав которого входит товар, и средняя выручка одной проданной штуки.\n")

    # чек по товарам
    g = df.groupby("Товар").agg(Выручка=("Сумма", "sum"), Штук=("Количество", "sum"),
                                Заказов=("id_заказа", "nunique"),
                                Категория=("Категория", "first")).reset_index()
    # средний чек заказа с товаром: сумма всех позиций в заказах, где есть товар
    order_total = df.groupby("id_заказа")["Сумма"].sum()
    df2 = df.copy()
    df2["Чек_заказа"] = df2["id_заказа"].map(order_total)
    chk = df2.groupby("Товар").agg(Ср_чек_заказа=("Чек_заказа", "mean"),
                                   Заказов=("id_заказа", "nunique")).reset_index()
    g = g.merge(chk[["Товар", "Ср_чек_заказа"]], on="Товар")
    g["Выручка_за_шт"] = g["Выручка"] / g["Штук"]
    g_top = g.sort_values("Ср_чек_заказа", ascending=False)

    A("**Топ-10 товаров по среднему чеку заказа (в состав которого входит товар):**\n")
    rows = [[r["Товар"], r["Категория"], fmt(r["Ср_чек_заказа"], 0),
             fmt(r["Заказов"]), fmt(r["Выручка"])] for _, r in g_top.head(10).iterrows()]
    A(md_table(["Товар", "Категория", "Ср. чек заказа, руб.", "Заказов",
                "Выручка, руб."], rows) + "\n")

    A("**Товары с самым низким средним чеком заказа:**\n")
    rows = [[r["Товар"], r["Категория"], fmt(r["Ср_чек_заказа"], 0),
             fmt(r["Заказов"]), fmt(r["Выручка_за_шт"], 0)]
            for _, r in g_top.tail(8).iloc[::-1].iterrows()]
    A(md_table(["Товар", "Категория", "Ср. чек заказа, руб.", "Заказов",
                "Ср. выручка за шт., руб."], rows) + "\n")

    # чек по клиентам
    cl = df2.groupby(["Клиент"]).agg(Заказов=("id_заказа", "nunique"),
                                     Сумма=("Сумма", "sum")).reset_index()
    cl["Средний_чек"] = cl["Сумма"] / cl["Заказов"]
    cl3 = cl[cl["Заказов"] >= 3].sort_values("Средний_чек", ascending=False)

    A(f"**Средний чек по клиентам** (показаны клиенты минимум с 3 заказами; "
      f"в среднем по всем — {fmt(avg_check, 2)} руб.):\n")
    rows = [[i + 1, r["Клиент"], fmt(r["Заказов"]), fmt(r["Средний_чек"], 0),
             fmt(r["Сумма"])] for i, (_, r) in enumerate(cl3.head(10).iterrows())]
    A(md_table(["№", "Клиент", "Заказов", "Средний чек, руб.", "Потрачено, руб."],
               rows) + "\n")
    A("Клиенты с самым низким средним чеком:\n")
    rows = [[r["Клиент"], fmt(r["Заказов"]), fmt(r["Средний_чек"], 0)]
            for _, r in cl3.tail(5).iterrows()]
    A(md_table(["Клиент", "Заказов", "Средний чек, руб."], rows) + "\n")

    A("### г) Вид оплаты по товарам (популярность)\n")
    pay = (df.groupby("Способ_оплаты").agg(Позиций=("Сумма", "size"),
                                            Заказов=("id_заказа", "nunique"),
                                            Сумма=("Сумма", "sum"))
             .sort_values("Заказов", ascending=False).reset_index())
    pay["Доля_заказов"] = pay["Заказов"] / orders * 100
    pay["Доля_суммы"] = pay["Сумма"] / total_sum * 100
    rows = [[i + 1, r["Способ_оплаты"], fmt(r["Заказов"]), pct(r["Доля_заказов"]),
             fmt(r["Сумма"]), pct(r["Доля_суммы"])] for i, r in pay.iterrows()]
    A("**Общая популярность способов оплаты:**\n")
    A(md_table(["№", "Способ оплаты", "Заказов", "Доля заказов", "Сумма, руб.",
                "Доля суммы"], rows) + "\n")

    pay_year = (df.pivot_table(index="Способ_оплаты", columns="Год",
                               values="id_заказа", aggfunc="nunique")
                  .fillna(0).astype(int))
    rows = [[idx] + [int(v) for v in r] for idx, r in pay_year.iterrows()]
    A("**Способ оплаты по годам (кол-во заказов):**\n")
    A(md_table(["Способ оплаты"] + [str(y) for y in YEARS], rows) + "\n")
    pay_year_pct = pay_year.div(per_year["Заказы"], axis=1) * 100
    rows = [[idx] + [pct(v) for v in r] for idx, r in pay_year_pct.iterrows()]
    A("**Доля заказов по годам:**\n")
    A(md_table(["Способ оплаты"] + [str(y) for y in YEARS], rows) + "\n")

    # вид оплаты для ТОП-10 товаров по выручке
    top10 = g.sort_values("Выручка", ascending=False).head(10)["Товар"].tolist()
    sub = df[df["Товар"].isin(top10)]
    pt = sub.pivot_table(index="Товар", columns="Способ_оплаты",
                         values="id_заказа", aggfunc="nunique").fillna(0)
    pt = pt.loc[[t for t in top10]]
    pt_pct = pt.div(pt.sum(axis=1), axis=0) * 100
    rows = []
    for idx, r in pt_pct.iterrows():
        best = r.idxmax()
        rows.append([idx, f"{best} ({r.max():.0f}%)".replace(".", ","),
                     " / ".join(f"{c}: {v:.0f}%".replace(".", ",")
                                for c, v in r.sort_values(ascending=False).items())])
    A("**Вид оплаты по товарам — ТОП-10 по выручке (доля заказов, %):**\n")
    A(md_table(["Товар", "Лидер оплаты", "Распределение"], rows) + "\n")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(pay["Способ_оплаты"], pay["Доля_заказов"], color="#4C6EF5")
    for i, v in enumerate(pay["Доля_заказов"]):
        ax.text(i, v + 0.5, f"{v:.1f}%".replace(".", ","), ha="center", fontsize=9)
    ax.set_ylabel("% заказов")
    ax.set_title("Способ оплаты: доля заказов, 2019–2021")
    plt.setp(ax.get_xticklabels(), rotation=15, ha="right")
    p4 = save(fig, "04_оплата.png")

    # ---------------------------------------------------------- 5. Сравнение
    A("## 5. Сравнение 2019, 2020 и 2021 годов\n")

    A("### а) Доставка или самовывоз — что популярнее по годам\n")
    rec = (df.pivot_table(index="Получение", columns="Год", values="id_заказа",
                          aggfunc="nunique").fillna(0).astype(int))
    rec_sum = (df.pivot_table(index="Получение", columns="Год", values="Сумма",
                              aggfunc="sum").fillna(0))
    rows = []
    for rtype in ["Доставка", "Самовывоз"]:
        row = [rtype]
        for y in YEARS:
            n = rec.loc[rtype, y]
            sh = n / per_year.loc[y, "Заказы"] * 100
            row.append(f"{fmt(n)} ({pct(sh)})")
        row.append(f"{fmt(rec.loc[rtype].sum())} "
                   f"({pct(rec.loc[rtype].sum() / orders * 100)})")
        rows.append(row)
    A(md_table(["Тип получения"] + [str(y) for y in YEARS] + ["Все годы"], rows) + "\n")
    A("Выручка по типу получения, руб.: " +
      "; ".join(f"{rt}: " + " / ".join(fmt(rec_sum.loc[rt, y]) for y in YEARS)
                for rt in ["Доставка", "Самовывоз"]) + "\n")

    fig, ax = plt.subplots(figsize=(7, 4.5))
    import numpy as np
    x = np.arange(len(YEARS))
    w = 0.35
    d = [rec.loc["Доставка", y] / per_year.loc[y, "Заказы"] * 100 for y in YEARS]
    s = [rec.loc["Самовывоз", y] / per_year.loc[y, "Заказы"] * 100 for y in YEARS]
    ax.bar(x - w / 2, d, w, label="Доставка", color="#4C6EF5")
    ax.bar(x + w / 2, s, w, label="Самовывоз", color="#F76707")
    for i in range(len(YEARS)):
        ax.text(i - w / 2, d[i] + 1, f"{d[i]:.0f}%", ha="center", fontsize=9)
        ax.text(i + w / 2, s[i] + 1, f"{s[i]:.0f}%", ha="center", fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(YEARS)
    ax.set_ylabel("% заказов")
    ax.set_ylim(0, 100)
    ax.set_title("Доставка vs самовывоз по годам")
    ax.legend()
    p5 = save(fig, "05_доставка_самовывоз.png")

    A("### б) Самые популярные товары — ТОП-5 по каждому году\n")
    for metric, mname in [("Выручка", "по выручке"), ("Штук", "по количеству штук")]:
        A(f"**ТОП-5 {mname}:**\n")
        rows = []
        for y in YEARS:
            sub = df[df["Год"] == y]
            t = (sub.groupby(["Товар", "Категория"])
                    .agg(Выручка=("Сумма", "sum"), Штук=("Количество", "sum"))
                    .reset_index())
            for by, label in [(metric, mname)]:
                top = t.sort_values(by, ascending=False).head(5)
                for i, (_, r) in enumerate(top.iterrows()):
                    val = fmt(r["Выручка"]) if metric == "Выручка" else fmt(r["Штук"])
                    rows.append([y, i + 1, r["Товар"], r["Категория"], val])
        A(md_table(["Год", "№", "Товар", "Категория",
                    "Выручка, руб." if metric == "Выручка" else "Продано, шт."],
                   rows) + "\n")

    A("### в) Средний чек в разрезе трёх лет\n")
    rows = [[y, fmt(per_year.loc[y, "Сумма"]), fmt(per_year.loc[y, "Заказы"]),
             fmt(per_year.loc[y, "Средний_чек"], 2),
             pct(per_year.loc[y, "Средний_чек"] / avg_check * 100 - 100)]
            for y in YEARS]
    A(md_table(["Год", "Сумма, руб.", "Заказов", "Средний чек, руб.",
                "Отклонение от среднего за 3 года"], rows) + "\n")
    A(f"Средний чек за три года: {fmt(avg_check, 2)} руб.\n")

    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar([str(y) for y in YEARS],
                  [per_year.loc[y, "Средний_чек"] for y in YEARS],
                  color=["#ADB5BD", "#4C6EF5", "#F76707"])
    ax.bar_label(bars, fmt="%.0f")
    ax.set_title("Средний чек по годам, руб.")
    p6 = save(fig, "06_средний_чек.png")

    # ---------------------------------------------------------- 6. Выводы
    A("### г) Выводы\n")
    d19 = rec.loc["Доставка", 2019] / per_year.loc[2019, "Заказы"] * 100
    d20 = rec.loc["Доставка", 2020] / per_year.loc[2020, "Заказы"] * 100
    d21 = rec.loc["Доставка", 2021] / per_year.loc[2021, "Заказы"] * 100
    leaders = {y: (df[df["Год"] == y].groupby("Товар")["Сумма"].sum().idxmax())
               for y in YEARS}
    lead_str = ", ".join(f"{y} г. — «{leaders[y]}»" for y in YEARS)
    growth20 = (per_year.loc[2020, "Сумма"] / per_year.loc[2019, "Сумма"] - 1) * 100
    growth21 = (per_year.loc[2021, "Сумма"] / per_year.loc[2020, "Сумма"] - 1) * 100
    top_cat_rev = cat.iloc[0]                       # топ по тратам
    top_cat_pop = pop.iloc[0]                       # топ по заказам
    share_elec_orders = pop.loc[pop["Категория"] == "Электроника", "Доля_заказов"].iloc[0]
    A(f"""1. **Рынок растёт.** Выручка выросла с {fmt(per_year.loc[2019, 'Сумма'])} руб. в 2019 г.
   до {fmt(per_year.loc[2021, 'Сумма'])} руб. в 2021 г. — прирост {pct(growth20)} в 2020 г.
   и {pct(growth21)} в 2021 г. Число заказов выросло с {fmt(per_year.loc[2019, 'Заказы'])}
   до {fmt(per_year.loc[2021, 'Заказы'])} (+{pct((per_year.loc[2021, 'Заказы'] / per_year.loc[2019, 'Заказы'] - 1) * 100)}).
2. **Пандемия 2020 г. сместила каналы в доставку.** Доля доставки: {pct(d19)} в 2019 г.
   → {pct(d20)} в 2020 г. → {pct(d21)} в 2021 г. Самовывоз в 2020 г. отступил на второе
   место и лишь частично вернулся в 2021 г. Пик спроса пришёлся на март–апрель 2020 г.
   (локдаун) и декабрь каждого года (новогодние подарки).
3. **Лидеры по выручке меняются:** {lead_str}. В пятёрке по выручке почти всегда
   электроника и одежда (дорогие товары), а по количеству штук — продукты питания
   и бытовая химия: трафик создают недорогие категории, выручку — дорогие.
4. **Средний чек почти не изменился:** {fmt(per_year.loc[2019, 'Средний_чек'], 2)} →
   {fmt(per_year.loc[2020, 'Средний_чек'], 2)} → {fmt(per_year.loc[2021, 'Средний_чек'], 2)} руб.
   Рост выручки обеспечивают прежде всего количество заказов и повторные покупки,
   а не удорожание корзины. Удержание — ключевой рычаг роста.
5. **Оплата цифровизируется:** доля СБП выросла с {pct(pay_year_pct.loc['СБП', 2019])}
   до {pct(pay_year_pct.loc['СБП', 2021])} заказов, онлайн-оплата — с
   {pct(pay_year_pct.loc['Онлайн-оплата на сайте', 2019])} до
   {pct(pay_year_pct.loc['Онлайн-оплата на сайте', 2021])}, а наличные упали с
   {pct(pay_year_pct.loc['Наличные при получении', 2019])} до
   {pct(pay_year_pct.loc['Наличные при получении', 2021])}. Это важно учитывать
   при планировании кассовых операций и логистики.
6. **Категорийный профиль:** по тратам №1 — {top_cat_rev['Категория']}
   ({pct(top_cat_rev['Доля'])} всех трат), а по популярности заказов №1 —
   {top_cat_pop['Категория']} ({pct(top_cat_pop['Доля_заказов'])} заказов содержат
   эту категорию). Электроника при этом попадается лишь в {pct(share_elec_orders)}
   заказов, но даёт {pct(top_cat_rev['Доля'])} выручки — типичная ассортиментная
   матрица «трафик из недорогих категорий + дорогие товары с высоким чеком».""")

    # ---------------------------------------------------------- чарты в конец
    A("\n## Графики (для сверки с дашбордом)\n")
    for p, cap in [(p1, "Траты по категориям"),
                   (p3, "Динамика по месяцам"),
                   (p5, "Доставка vs самовывоз"),
                   (p6, "Средний чек по годам"),
                   (p4, "Способы оплаты")]:
        A(f"![{cap}](charts/{os.path.basename(p)})\n")

    report = "\n".join(md)
    with open(os.path.join(OUT, "Аналитика.md"), "w", encoding="utf-8") as f:
        f.write(report)
    print("Записано:", os.path.join(OUT, "Аналитика.md"))
    print("Графики:", ", ".join(sorted(os.listdir(CHARTS))))


if __name__ == "__main__":
    main()
