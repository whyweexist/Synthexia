# 🚀 Synthexia

**Decentralized AI-Powered Synthetic Data Marketplace on Sei Blockchain**

Synthexia is a decentralized marketplace for creating, verifying, and trading AI-generated synthetic datasets. Built on the high-performance Sei blockchain, it provides a secure, transparent, and efficient platform for data scientists, researchers, and organizations to monetize and access high-quality synthetic data powered by advanced AI models.

## 🎯 Live Demo

- **MVP Deployment**: Coming soon
- **Sei Devnet**: Fully deployed 


## 🌟 Key Features

### 🤖 **AI-Powered Dataset Generation**
- **Multiple AI Models**: OpenAI GPT-4o, GPT-4o-mini, Anthropic Claude 3.5
- **Predefined Schemas**: E-commerce, Healthcare, Financial, Customer Reviews
- **Custom Schemas**: Create your own data structures with field-level constraints
- **Smart Validation**: Lenient Zod validation for flexible data generation
- **Batch Generation**: Generate 10-10,000 samples in seconds

### 🔐 **Decentralized Storage**
- **Pinata IPFS**: Primary storage provider with fast uploads (5-10s)
- **Lighthouse**: Secondary provider with encryption support
- **Content Addressing**: Immutable CIDs for permanent data access
- **Gateway Support**: Multiple IPFS gateways for reliable retrieval
- **Metadata Management**: Rich metadata with timestamps, creators, and schemas

### 💰 **Marketplace & Trading**
- **Dataset Monetization**: Set prices and earn from synthetic datasets
- **Secure Payments**: MockUSDC token-based transactions
- **Access Control**: Granular permissions and ownership management
- **Instant Access**: Immediate dataset access after purchase
- **Revenue Tracking**: Comprehensive analytics for creators

### ✅ **Verification System**
- **On-Chain Verification**: Cryptographic verification of dataset authenticity
- **Quality Metrics**: Comprehensive data quality assessment
- **Verification Dashboard**: Track verification status and history
- **Verifier Network**: Decentralized verification by trusted nodes
- **Audit Trail**: Complete history of all verifications

### 📊 **Advanced Analytics**
- **Marketplace Insights**: Real-time analytics and market trends
- **Dataset Statistics**: Downloads, purchases, and usage metrics
- **User Dashboard**: Comprehensive management for creators and buyers
- **Performance Tracking**: Monitor dataset performance and revenue

### 🎨 **Modern User Experience**
- **Responsive Design**: Beautiful UI with Tailwind CSS and Shadcn/UI
- **Dark/Light Mode**: Seamless theme switching
- **Wallet Integration**: RainbowKit with Sei Global Wallet support
- **Real-time Updates**: Live transaction and upload status
- **Confetti Celebrations**: Delightful success animations

## 🏗️ Architecture

### Smart Contracts
- **Synthexia.sol**: Main marketplace contract for dataset management and trading
- **SynthexiaDatasetNFT.sol**: ERC721 NFT representation of dataset ownership
- **SynthexiaVerifier.sol**: Cryptographic verification system for authenticity
- **MockUSDC.sol**: Test USDC token for development and testing

### Frontend Application
- **Next.js 14**: Modern React framework with App Router
- **TypeScript**: Type-safe development environment
- **Wagmi & RainbowKit**: Web3 wallet integration and blockchain interactions
- **Tailwind CSS & Shadcn/UI**: Beautiful, responsive user interface
- **Vercel AI SDK**: Unified interface for multiple AI providers

### Storage & Infrastructure
- **Pinata**: Primary IPFS provider with JWT authentication
- **Lighthouse**: Secondary provider with encryption capabilities
- **IPFS Gateways**: Multiple gateways for reliable content delivery

## 🛠️ Tech Stack

- **Frontend**: Next.js 14, React 18, TypeScript, Tailwind CSS
- **Blockchain**: Sei EVM (Arctic 1), Hardhat, Ethers.js v6
- **Wallet Integration**: RainbowKit, Wagmi v2, Sei Global Wallet
- **Storage**: IPFS (Pinata, Lighthouse)
- **AI Models**: OpenAI GPT-4o, Anthropic Claude 3.5
- **Data Visualization**: Recharts, React Table
- **Form Handling**: React Hook Form, Zod validation
- **UI Components**: Shadcn/UI, Radix UI, Lucide Icons
- **State Management**: React Query (TanStack Query)

## 🚀 Quick Start

### Prerequisites
- **Node.js** 18+ and npm/yarn/bun
- **Git** for version control
- **MetaMask** or compatible Web3 wallet
- **Sei Devnet** testnet tokens (get from faucet)

### Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/synthexia.git
   cd Synthexia-sei
   ```

2. **Install dependencies**
   ```bash
   # Install contract dependencies
   cd contracts
   npm install
   
   # Install frontend dependencies
   cd ../app
   bun install  # or npm install / yarn install
   ```

3. **Environment Setup**
   
   Create `.env` file in the `app` directory:
   ```env
   # Pinata IPFS (Required)
   NEXT_PUBLIC_PINATA_JWT=your_pinata_jwt_token_here
   NEXT_PUBLIC_PINATA_API=your_pinata_api_key
   NEXT_PUBLIC_PINATA_SECRET=your_pinata_secret_key
   
   # Lighthouse (Optional - for encryption)
   NEXT_PUBLIC_LIGHTHOUSE_API_KEY=your_lighthouse_api_key
   
   # AI Model Providers (Required for generation)
   NEXT_PUBLIC_OPENAI_API_KEY=your_openai_api_key
   NEXT_PUBLIC_ANTHROPIC_API_KEY=your_anthropic_api_key
   
   # Network Configuration (Default: Sei Devnet)
   NEXT_PUBLIC_DEFAULT_CHAIN_ID=713715
   ```

   **⚠️ IMPORTANT:** Do NOT add quotes around environment variable values!

4. **Get API Keys**

   **Pinata (Required):**
   1. Visit https://pinata.cloud and sign up
   2. Go to API Keys → Create JWT
   3. Enable `pinFileToIPFS` and `pinJSONToIPFS` permissions
   4. Copy JWT token (without quotes!)

   **OpenAI (Required for AI generation):**
   1. Visit https://platform.openai.com
   2. Create API key
   3. Copy key

   **Lighthouse (Optional):**
   1. Visit https://lighthouse.storage
   2. Get API key from dashboard

5. **Deploy Smart Contracts** (Optional - already deployed on Sei Devnet)
   ```bash
   cd contracts
   npx hardhat compile
   npx hardhat run scripts/deploy.js --network seiDevnet
   ```

6. **Start the Development Server**
   ```bash
   cd app
   bun run dev  # or npm run dev
   ```

7. **Access the Application**
   Open [http://localhost:3000](http://localhost:3000) in your browser

8. **Connect Wallet to Sei Devnet**
   - Network Name: Sei Devnet (Arctic 1)
   - RPC URL: `https://evm-rpc.arctic-1.seinetwork.io`
   - Chain ID: `713715`
   - Currency: SEI
   - Get testnet SEI: https://atlantic-2.app.sei.io/faucet

## 📖 Usage Guide

### For Dataset Creators

1. **Connect Your Wallet**
   - Click "Connect Wallet" and select MetaMask or Sei Global Wallet
   - Ensure you're connected to Sei Devnet (Chain ID: 713715)
   - Get testnet SEI from the faucet if needed

2. **Generate a Dataset**
   - Navigate to `/generate` page
   - Select AI model (GPT-4o recommended)
   - Choose a predefined schema or create custom one
   - Set sample count (10-10,000)
   - Click "Generate Dataset"
   - Wait for AI generation (10-30 seconds)

3. **Upload to IPFS**
   - Dataset automatically uploads to Pinata after generation
   - Receive CID (Content Identifier) for your dataset
   - Upload time: 5-10 seconds for most datasets

4. **Publish to Blockchain**
   - Set dataset name, description, and price
   - Choose visibility (public/private)
   - Click "Publish to Blockchain"
   - Approve transaction in wallet
   - Dataset becomes tradeable with NFT minted

5. **Manage Your Datasets**
   - View all your datasets in `/profile`
   - Monitor downloads and revenue
   - Update pricing and metadata
   - Track verification status

### For Dataset Buyers

1. **Browse the Marketplace**
   - Visit `/marketplace` to explore datasets
   - Filter by category, price, or quality
   - Preview dataset samples
   - Check verification status

2. **Purchase Datasets**
   - Select desired dataset
   - Review price and metadata
   - Click "Purchase Dataset"
   - Approve USDC token transaction
   - Gain immediate access

3. **Access Your Datasets**
   - View purchased datasets in `/profile`
   - Download in JSON or CSV format
   - Access via IPFS gateway
   - View detailed analytics

## 📁 Project Structure

```
Synthexia-sei/
├── app/                          # Next.js frontend application
│   ├── public/                   # Static assets
│   └── src/
│       ├── app/                  # Next.js app router pages
│       │   ├── generate/         # Dataset generation
│       │   ├── marketplace/      # Dataset marketplace
│       │   ├── profile/          # User profile
│       │   └── verify/           # Verification system
│       ├── components/           # React components
│       │   ├── ui/              # Shadcn/UI components
│       │   ├── dataset/         # Dataset-specific components
│       │   └── marketplace/     # Marketplace components
│       ├── hooks/               # Custom React hooks
│       │   ├── blockchain/      # Web3 hooks
│       │   └── storage/         # IPFS hooks
│       ├── lib/                 # Utility functions
│       │   ├── ai-generators.ts # AI model integrations
│       │   ├── ipfs.ts          # IPFS storage
│       │   ├── web3.ts          # Blockchain interactions
│       │   └── schemas.ts       # Dataset schemas
│       ├── abi/                 # Contract ABIs
│       └── deployments/         # Contract addresses
├── contracts/                    # Solidity smart contracts
│   ├── src/                     # Contract source files
│   │   ├── Synthexia.sol
│       │   ├── SynthexiaDatasetNFT.sol
│   │   ├── SynthexiaVerifier.sol
│   │   └── MockUSDC.sol
│   ├── scripts/                 # Deployment scripts
│   └── test/                    # Contract tests
├── documents/                    # Documentation
│   ├── IPFS_IMPLEMENTATION.md
│   ├── BUILD_SUCCESS_SUMMARY.md
│   └── IMPLEMENTATION_SUMMARY.md
└── README.md                     # This file
```

## 🔑 Key Components

### Smart Contracts
- **`Synthexia.sol`**: Main marketplace contract for dataset management, trading, and access control
- **`SynthexiaDatasetNFT.sol`**: ERC721 NFT contract representing dataset ownership
- **`SynthexiaVerifier.sol`**: Verification system for dataset authenticity and quality
- **`MockUSDC.sol`**: Test USDC token for payments (6 decimals)

### Frontend Pages
- **`/`**: Landing page with features and call-to-action
- **`/generate`**: AI-powered dataset generation workflow
- **`/marketplace`**: Browse and purchase datasets
- **`/profile`**: User dashboard with owned and purchased datasets
- **`/verify`**: Submit datasets for verification
- **`/verify/dashboard`**: Verification status and history
- **`/analytics`**: Marketplace analytics and insights

### Core Libraries
- **`ai-generators.ts`**: OpenAI and Anthropic integration with Vercel AI SDK
- **`ipfs.ts`**: Pinata and Lighthouse IPFS storage
- **`web3.ts`**: Ethers.js v6 blockchain interactions
- **`schemas.ts`**: Predefined and custom dataset schemas
- **`synthetic-generation-service.ts`**: Dataset generation orchestration

## 🧪 Testing

### Smart Contract Tests
```bash
cd contracts
npx hardhat test
npx hardhat coverage
```

### Frontend Testing
```bash
cd app
bun run test  # or npm run test
```

### Manual Testing Flow
1. Connect wallet to Sei Devnet
2. Mint test USDC tokens
3. Generate small dataset (10 samples)
4. Verify upload to Pinata
5. Publish to blockchain
6. Purchase dataset with different wallet
7. Verify access and download

## 🚀 Deployment

### Smart Contracts
```bash
cd contracts
npx hardhat compile
npx hardhat run scripts/deploy.js --network seiDevnet
# Update addresses in app/src/deployments/seiDevnet.json
```

### Frontend (Vercel)
```bash
cd app
vercel --prod
# Configure environment variables in Vercel dashboard
```

### Environment Variables for Production
```env
NEXT_PUBLIC_PINATA_JWT=your_production_jwt
NEXT_PUBLIC_OPENAI_API_KEY=your_production_key
NEXT_PUBLIC_DEFAULT_CHAIN_ID=713715
```

## 📊 Performance Metrics

### Upload Performance
| Dataset Size | Generation | Upload | Total |
|--------------|-----------|--------|-------|
| 10 samples | ~5s | ~2s | ~7s |
| 100 samples | ~15s | ~5s | ~20s |
| 1000 samples | ~60s | ~10s | ~70s |

### Cost Comparison
| Operation | Gas Cost (SEI) | USDC Fee |
|-----------|---------------|----------|
| Create Dataset | ~0.001 SEI | 0 |
| Lock Dataset | ~0.0005 SEI | 0 |
| Purchase | ~0.0008 SEI | 2.5% |

## 🤝 Contributing

We welcome contributions! Please follow these steps:

1. Fork the repository
2. Create feature branch: `git checkout -b feature/amazing-feature`
3. Commit changes: `git commit -m 'Add amazing feature'`
4. Push to branch: `git push origin feature/amazing-feature`
5. Open Pull Request

### Development Guidelines
- Follow TypeScript best practices
- Write tests for new features
- Ensure code passes linting: `bun run lint`
- Update documentation for significant changes
- Use conventional commits

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🔗 Links

- **Documentation**: See `/documents` folder
- **Sei Network**: https://www.sei.io
- **Pinata**: https://pinata.cloud
- **OpenAI**: https://platform.openai.com

## 🙏 Acknowledgments

- **Sei Foundation** for high-performance blockchain infrastructure
- **Pinata** for reliable IPFS storage
- **OpenAI & Anthropic** for powerful AI models
- **Vercel** for AI SDK and hosting platform
- **Shadcn/UI** for beautiful component library


**Built with ❤️ for the Sei Ecosystem**

*Synthexia - Empowering AI-driven data markets on the fastest blockchain*
