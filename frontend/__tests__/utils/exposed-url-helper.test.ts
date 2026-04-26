import { describe, it, expect, beforeEach, afterEach } from "vitest";
import { transformLoopbackUrl } from "#/utils/exposed-url-helper";

describe("transformLoopbackUrl", () => {
  const originalLocation = window.location;

  function setHostname(hostname: string) {
    Object.defineProperty(window, "location", {
      value: { ...originalLocation, hostname },
      writable: true,
    });
  }

  beforeEach(() => {
    setHostname("192.168.1.50");
  });

  afterEach(() => {
    Object.defineProperty(window, "location", {
      value: originalLocation,
      writable: true,
    });
  });

  it("returns null/undefined inputs unchanged", () => {
    expect(transformLoopbackUrl(null)).toBeNull();
    expect(transformLoopbackUrl(undefined)).toBeNull();
    expect(transformLoopbackUrl("")).toBe("");
  });

  it("rewrites localhost to the browser hostname", () => {
    expect(transformLoopbackUrl("http://localhost:54321/foo")).toBe(
      "http://192.168.1.50:54321/foo",
    );
  });

  it("rewrites 127.0.0.1 to the browser hostname", () => {
    expect(transformLoopbackUrl("http://127.0.0.1:54321/foo")).toBe(
      "http://192.168.1.50:54321/foo",
    );
  });

  it("preserves URLs that are already non-loopback", () => {
    const input = "http://example.com:8080/foo";
    expect(transformLoopbackUrl(input)).toBe(input);
  });

  it("does not rewrite when the page itself is loaded from loopback", () => {
    setHostname("localhost");
    const input = "http://localhost:54321/foo";
    expect(transformLoopbackUrl(input)).toBe(input);
  });

  it("returns invalid URLs unchanged", () => {
    expect(transformLoopbackUrl("not-a-url")).toBe("not-a-url");
  });
});
