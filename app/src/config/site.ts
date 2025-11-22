import { SiteConfig } from "@/types"

import { env } from "@/env.mjs"

export const siteConfig: SiteConfig = {
  name: "Synthexia",
  author: "Synthexia Team",
  description:
    "Decentralized marketplace for AI-generated scientific datasets with verifiable provenance on Sei blockchain.",
  keywords: ["Synthexia", "AI", "Datasets", "Sei", "Blockchain", "DeSci", "Scientific Research", "Machine Learning", "IPFS", "Verification"],
  url: {
    base: env.NEXT_PUBLIC_APP_URL,
    author: "#",
  },
  links: {
    github: "https://github.com/whyweexist/synthexia",
  },
  ogImage: `${env.NEXT_PUBLIC_APP_URL}/og.jpg`,
}
