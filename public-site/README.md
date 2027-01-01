# Public website — Kantor Virtual Parenting ID

This directory is the public-facing landing page only. It contains no dashboard code, operational status feed, Drive links, production queue, OAuth material, or CEO controls.

## Vercel project configuration

Create a separate Vercel project connected to this repository:

- Project name: `kantor-virtual-parenting-public`
- Team: `cacaspd`
- Root Directory: `public-site`
- Framework Preset: Other
- Build Command: leave empty
- Output Directory: `.`
- Production Branch: `main`
- Domain: `kantor-virtual-parenting.vercel.app`
- Deployment Protection: disabled for this public project only

Keep the existing `kantor-virtual-parenting` Vercel project unchanged and protected by SSO. It remains the CEO portal/dashboard. Do not move its domain or disable its SSO protection.

## Security boundary

Do not add API routes, status feeds, internal documents, Drive URLs, credentials, private video metadata, or CEO dashboard assets to this directory. Public website content must remain static and independent of production workflow state.

Before assigning the canonical domain, verify that the public project serves only this directory and that the CEO project remains SSO-protected on its separate Vercel URL/domain.
