export async function poll(env) {
  let timer;
  try {
    if (env.hidden()) return;
    const controller = new env.AbortController();
    env.onSnapshot(await Promise.race([
      new Promise((_, reject) => {
        timer = env.setTimeout(() => {
          reject(new Error("Snapshot timed out"));
          controller.abort();
        }, env.timeout);
      }),
      env.fetch("/snapshot.json", { cache: "no-store", signal: controller.signal }).then(response => {
        if (!response.ok) throw new Error("Snapshot request failed");
        return response.json();
      }),
    ]));
  } catch {
  } finally {
    if (timer !== undefined) env.clearTimeout(timer);
    env.setTimeout(() => poll(env), env.interval);
  }
}
