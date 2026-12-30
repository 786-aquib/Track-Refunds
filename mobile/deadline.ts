export class TransientReadError extends Error {}

export async function bounded<T>(
  work: (signal: AbortSignal) => Promise<T>,
  ms: number,
) {
  const controller = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<never>((_, reject) => {
    timer = setTimeout(() => {
      reject(new TransientReadError("Connection timed out. Please try again."));
      controller.abort();
    }, ms);
  });
  try {
    return await Promise.race([work(controller.signal), timeout]);
  } finally {
    clearTimeout(timer);
  }
}

// A suspended tab can resume with a dead connection. Only replay safe reads.
// Keep one long attempt for a sleeping host, with a short final recovery.
export async function readWithRecovery<T>(
  read: (signal: AbortSignal) => Promise<T>,
  active: () => boolean,
  budgets = [60000, 20000],
  pause = 800,
): Promise<T> {
  for (let i = 0; ; i++) {
    if (!active()) throw new Error("Account changed.");
    try {
      return await bounded(read, budgets[i]);
    } catch (error) {
      if (!(error instanceof TransientReadError) || i + 1 >= budgets.length || !active())
        throw error;
      await new Promise((resolve) => setTimeout(resolve, pause));
    }
  }
}
