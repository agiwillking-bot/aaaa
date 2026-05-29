#!/usr/bin/env node

const TWSE_STOCK_DAY_URL = "https://www.twse.com.tw/rwd/zh/afterTrading/STOCK_DAY";

function usage() {
  console.log("用法：node stock-volume.js <股票代號> [YYYY-MM-DD 或 YYYYMMDD]");
  console.log("範例：node stock-volume.js 2330 2026-05-29");
}

function parseDate(input) {
  const raw = input || new Date().toISOString().slice(0, 10);
  const match = raw.match(/^(\d{4})-?(\d{2})-?(\d{2})$/);
  if (!match) {
    throw new Error("日期格式請用 YYYY-MM-DD 或 YYYYMMDD");
  }

  const [, year, month, day] = match;
  const date = new Date(Date.UTC(Number(year), Number(month) - 1, Number(day)));
  if (
    date.getUTCFullYear() !== Number(year) ||
    date.getUTCMonth() + 1 !== Number(month) ||
    date.getUTCDate() !== Number(day)
  ) {
    throw new Error("日期不存在");
  }

  return {
    date,
    twseDate: `${year}${month}${day}`,
    display: `${year}-${month}-${day}`,
  };
}

function rocToIso(value) {
  const [rocYear, month, day] = value.split("/").map(Number);
  return `${rocYear + 1911}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

function parseNumber(value) {
  return Number(String(value).replaceAll(",", ""));
}

async function fetchMonth(stockNo, twseDate) {
  const params = new URLSearchParams({
    date: twseDate,
    stockNo,
    response: "json",
  });
  const response = await fetch(`${TWSE_STOCK_DAY_URL}?${params}`, {
    headers: { "User-Agent": "Mozilla/5.0" },
  });

  if (!response.ok) {
    throw new Error(`TWSE HTTP ${response.status}`);
  }

  return response.json();
}

async function main() {
  const [, , stockNo, dateArg] = process.argv;
  if (!stockNo || stockNo === "-h" || stockNo === "--help") {
    usage();
    process.exit(stockNo ? 0 : 1);
  }

  const queryDate = parseDate(dateArg);
  const payload = await fetchMonth(stockNo, queryDate.twseDate);

  if (payload.stat !== "OK") {
    throw new Error(payload.stat || "TWSE 查詢失敗");
  }

  const row = (payload.data || []).find((item) => rocToIso(item[0]) === queryDate.display);
  if (!row) {
    throw new Error(`${stockNo} 在 ${queryDate.display} 沒有成交資料，可能是假日或尚未收盤。`);
  }

  const shares = parseNumber(row[1]);
  const amount = parseNumber(row[2]);

  console.log(`股票代號：${stockNo}`);
  console.log(`日期：${queryDate.display}`);
  console.log(`成交股數：${shares.toLocaleString("zh-TW")} 股`);
  console.log(`成交張數：${(shares / 1000).toLocaleString("zh-TW", { maximumFractionDigits: 0 })} 張`);
  console.log(`成交金額：${amount.toLocaleString("zh-TW")} 元`);
  console.log(`開高低收：${row[3]} / ${row[4]} / ${row[5]} / ${row[6]}`);
}

main().catch((error) => {
  console.error(`查詢失敗：${error.message}`);
  process.exit(1);
});
