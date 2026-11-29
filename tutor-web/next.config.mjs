/** @type {import('next').NextConfig} */
const nextConfig = {
  // A phone on the same Wi-Fi hits this by LAN address, which Next otherwise
  // treats as a cross-origin dev request.
  allowedDevOrigins: ["192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12"],
  // /api/* is handled by app/api/[...path]/route.ts, which forwards to the
  // tutor server and adds the access token. A rewrite could not add a header.
};
export default nextConfig;
