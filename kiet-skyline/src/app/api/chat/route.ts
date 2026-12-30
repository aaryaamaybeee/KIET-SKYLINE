import { NextResponse } from "next/server";
import { runQuery } from "@/lib/agents";
export async function POST(req: Request) {
  try {
    const { message } = await req.json();
    if (typeof message !== "string" || !message.trim()) return NextResponse.json({ error: "Empty message" }, { status: 400 });
    return NextResponse.json(await runQuery(message.slice(0, 300)));
  } catch {
    return NextResponse.json({ error: "Could not process the question. Try again." }, { status: 500 });
  }
}
