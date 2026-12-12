import fs from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";

export async function GET() {
  const candidates = [
    path.resolve(process.cwd(), "../shared/evaluation/results.json"),
    path.resolve(process.cwd(), "shared/evaluation/results.json"),
  ];
  for (const p of candidates) {
    if (fs.existsSync(p)) {
      const raw = fs.readFileSync(p, "utf-8");
      return NextResponse.json(JSON.parse(raw));
    }
  }
  return NextResponse.json({ generated_at: null, tasks: {}, model_comparisons: [] });
}
