import { createOpenAI } from "@ai-sdk/openai";
import { streamText } from "ai";

const openai = createOpenAI({
  apiKey: "sk-test",
  baseURL: "http://localhost:4000/v1",
});

const result = streamText({
  model: openai.chat("openrouter/google/gemini-3.5-flash"),
  prompt: "say hi in exactly one word",
});

for await (const part of result.fullStream) {
  if (part.type === "finish") {
    console.log("FINISH totalUsage:", JSON.stringify(part.totalUsage));
  }
  if (part.type === "finish-step") {
    console.log("FINISH-STEP usage:", JSON.stringify(part.usage));
  }
}

console.log("awaited totalUsage:", JSON.stringify(await result.totalUsage));
