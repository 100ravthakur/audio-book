/** @type {import('next').NextConfig} */
const nextConfig = {
  // A phone on the same Wi-Fi hits this by LAN address, which Next otherwise
  // treats as a cross-origin dev request.
  allowedDevOrigins: ["192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12"],
  async rewrites() {
    // The browser talks to /api/* and Next forwards to the Python backend,
    // so there is no CORS and no API base URL baked into the bundle.
    return [{ source: "/api/:path*", destination: `${process.env.LEARNOS_API || "http://127.0.0.1:8800"}/api/:path*` }];
  },
};
export default nextConfig;
