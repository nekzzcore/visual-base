#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Подготовка «единых таблиц по годам» из сырого файла:
  1) Приводим ФИО клиентов в порядок (регистр, пробелы, точки, инициалы — по справочнику);
  2) Добавляем Год и столбец «Месяц» вида «01 Январь» (ноль в начале — для корректной сортировки);
  3) Разворачиваем дату в ISO, приводим типы;
  4) Сохраняем 3 таблицы по годам + объединённую таблицу + Excel со всеми листами.
Выход:
  data/processed/2019.csv, 2020.csv, 2021.csv
  data/processed/sales_2019_2021_все.csv
  data/processed/sales_2019_2021.xlsx  (листы: 2019, 2020, 2021, Все данные)
"""
import csv
import os
import re
from datetime import datetime

import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw")
PROC = os.path.join(BASE, "data", "processed")

MONTHS_RU = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
             "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]

COLS_OUT = ["id_заказа", "дата_заказа", "Год", "Месяц", "Номер_месяца",
            "id_клиента", "Клиент", "Товар", "Категория", "Количество",
            "Цена", "Сумма", "Способ_оплаты", "Получение"]


def fix_spaces(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def capitalize_word(w: str) -> str:
    # «иванова-петрова» -> «Иванова-Петрова»
    return "-".join(p[:1].upper() + p[1:].lower() if p else p for p in w.split("-"))


def normalize_fio(s: str) -> str:
    """Приводит ФИО к виду «Фамилия Имя Отчество»."""
    s = fix_spaces(s)
    s = s.strip(".,;:")
    s = " ".join(s.split())
    return " ".join(capitalize_word(w) for w in s.split(" "))


def is_initials(s: str) -> bool:
    """Проверка формата «Фамилия И. О."""
    return bool(re.fullmatch(r"[А-Яа-яЁё-]+\s[А-Яа-яЁё]\.\s?[А-Яа-яЁё]\.?", fix_spaces(s)))


def main():
    os.makedirs(PROC, exist_ok=True)

    ref = {}
    with open(os.path.join(RAW, "справочник_клиентов.csv"), encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter=";"):
            ref[row["id_клиента"]] = row["эталонное_фио"]

    df = pd.read_csv(os.path.join(RAW, "sales_raw_2019_2021.csv"), sep=";", encoding="utf-8")

    # --- 1. чистка ФИО -----------------------------------------------------
    fixed_by_ref = 0
    fixed_norm = 0
    fios = []
    for cid, raw in zip(df["id_клиента"], df["клиент"]):
        canon = ref[cid]
        if is_initials(raw):
            fios.append(canon)          # инициалы -> полное ФИО из справочника
            fixed_by_ref += 1
        else:
            norm = normalize_fio(raw)
            if norm != raw:
                fixed_norm += 1
            # если нормализация не совпала с эталоном (например, «ИВАНОВА» без
            # справочной информации об отчестве) — берём эталон из справочника
            fios.append(norm if norm.split()[0] == canon.split()[0] else canon)
    df["Клиент"] = fios

    # --- 2. даты, Год, Месяц «01 Январь» -----------------------------------
    dt = pd.to_datetime(df["дата_заказа"], format="%d.%m.%Y")
    df["дата_заказа"] = dt.dt.strftime("%Y-%m-%d")
    df["Год"] = dt.dt.year
    df["Номер_месяца"] = dt.dt.month
    df["Месяц"] = df["Номер_месяца"].map(lambda m: f"{m:02d} {MONTHS_RU[m-1]}")

    df = df.rename(columns={
        "товар": "Товар", "категория": "Категория", "количество": "Количество",
        "цена_за_шт": "Цена", "сумма": "Сумма", "способ_оплаты": "Способ_оплаты",
        "получение": "Получение",
    })
    df = df[COLS_OUT].sort_values(["дата_заказа", "id_заказа"]).reset_index(drop=True)

    # --- 3. три таблицы по годам + объединённая ----------------------------
    paths = {}
    for year in (2019, 2020, 2021):
        part = df[df["Год"] == year].copy()
        p = os.path.join(PROC, f"{year}.csv")
        part.to_csv(p, index=False, encoding="utf-8", sep=";")
        paths[year] = p
        print(f"{year}: строк={len(part)}, заказов={part['id_заказа'].nunique()}, "
              f"сумма={part['Сумма'].sum():,.0f} руб.")

    all_path = os.path.join(PROC, "sales_2019_2021_все.csv")
    df.to_csv(all_path, index=False, encoding="utf-8", sep=";")

    xlsx_path = os.path.join(PROC, "sales_2019_2021.xlsx")
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as xw:
        for year in (2019, 2020, 2021):
            df[df["Год"] == year].to_excel(xw, sheet_name=str(year), index=False)
        df.to_excel(xw, sheet_name="Все данные", index=False)

    print(f"\nИсправлено ФИО: инициалы->полное ({fixed_by_ref}), "
          f"регистр/пробелы/пунктуация ({fixed_norm})")
    print(f"Файлы:\n  " + "\n  ".join(list(paths.values()) + [all_path, xlsx_path]))
    print(f"Всего строк: {len(df)}, уникальных клиентов: {df['Клиент'].nunique()}")


if __name__ == "__main__":
    main()
