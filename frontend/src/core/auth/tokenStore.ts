/** Token persistence. Async so that mobile secure storage fits the same interface. */
export interface TokenStore {
  load(): Promise<string | null>;
  save(token: string | null): Promise<void>;
}

export class MemoryTokenStore implements TokenStore {
  private token: string | null = null;
  async load() {
    return this.token;
  }
  async save(token: string | null) {
    this.token = token;
  }
}
