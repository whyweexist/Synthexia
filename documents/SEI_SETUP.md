# SynthNet on Sei Blockchain - Setup Guide

This guide covers setting up SynthNet on the Sei blockchain, including smart contract deployment and frontend configuration.

## Prerequisites

- Node.js (v18+ recommended)
- npm or yarn
- MetaMask or another Ethereum-compatible wallet configured for Sei
- Git

## Environment Setup

1. **Clone and Install Dependencies**
   ```bash
   git clone <repo-url>
   cd agent-thetic
   
   # Install frontend dependencies
   cd app
   npm install
   
   # Install contract dependencies
   cd ../contracts
   npm install
   ```

2. **Configure Environment Variables**
   Create a `.env.local` file in the `app` directory:
   ```env
   # App Configuration
   NEXT_PUBLIC_APP_URL=http://localhost:3000
   
   # Sei Blockchain Configuration
   NEXT_PUBLIC_DEFAULT_CHAIN_ID=1329  # Sei Mainnet (713715 for testnet)
   NEXT_PUBLIC_SEI_MAINNET_RPC=https://evm-rpc.sei-apis.com
   NEXT_PUBLIC_SEI_TESTNET_RPC=https://evm-rpc-testnet.sei-apis.com
   
   # Storage Services
   NEXT_PUBLIC_WEB3STORAGE_TOKEN=your_web3_storage_token_here
   
   # Wallet Integration
   NEXT_PUBLIC_WALLETCONNECT_PROJECT_ID=your_walletconnect_project_id_here
   
   # AI Model Providers
   OPENAI_API_KEY=your_openai_api_key_here
   ANTHROPIC_API_KEY=your_anthropic_api_key_here
   ```

3. **Configure Private Key for Deployment**
   Create a `.env` file in the `contracts` directory:
   ```env
   PRIVATE_KEY=your_private_key_here
   ```

## Sei Network Configuration

### Adding Sei to MetaMask

**Sei Mainnet:**
- Network Name: Sei
- RPC URL: https://evm-rpc.sei-apis.com
- Chain ID: 1329
- Currency Symbol: SEI
- Block Explorer: https://seitrace.com

**Sei Testnet (Atlantic 2):**
- Network Name: Sei Atlantic 2
- RPC URL: https://evm-rpc-testnet.sei-apis.com
- Chain ID: 713715
- Currency Symbol: SEI
- Block Explorer: https://seitrace.com/?chain=atlantic-2

## Smart Contract Deployment

### Deploy to Sei Testnet

1. **Ensure you have testnet SEI tokens**
   - Get testnet SEI from [Sei Faucet](https://sei-faucet.com/)

2. **Deploy contracts**
   ```bash
   cd contracts
   npx hardhat run scripts/deploy-sei.js --network seiTestnet
   ```

3. **Verify deployment**
   The script will output contract addresses and save them to deployment files.

### Deploy to Sei Mainnet

1. **Ensure you have mainnet SEI tokens**
   - Purchase SEI from exchanges or bridge from other networks

2. **Deploy contracts**
   ```bash
   cd contracts
   npx hardhat run scripts/deploy-sei.js --network seiMainnet
   ```

## Frontend Configuration

After successful contract deployment:

1. **Update deployment configurations**
   The deployment script automatically updates the following files:
   - `app/src/deployments/seiMainnet.json` or `app/src/deployments/seiTestnet.json`

2. **Start the development server**
   ```bash
   cd app
   npm run dev
   ```

3. **Access the application**
   Open [http://localhost:3000](http://localhost:3000) in your browser.

## Key Features on Sei

### Enhanced Performance
- **Parallel Execution**: Sei's parallel EVM provides faster transaction processing
- **Optimistic Parallelization**: Automatic optimization for smart contract interactions
- **Low Gas Costs**: Efficient transaction processing with minimal fees

### IPFS Integration
- Datasets are stored on IPFS for decentralized access
- Content-addressed storage ensures data integrity
- Compatible with existing IPFS infrastructure

### USDC Integration
- Native USDC support on Sei
- 6-decimal precision for pricing
- Seamless integration with DeFi ecosystem

## Verification and Testing

### Smart Contract Verification

After deployment, verify contracts on Seitrace:

```bash
# Example verification commands (replace with actual addresses)
npx hardhat verify --network seiMainnet <CONTRACT_ADDRESS> <CONSTRUCTOR_ARGS>
```

### Frontend Testing

1. **Connect Wallet**: Use MetaMask with Sei network
2. **Create Dataset**: Test dataset creation and IPFS upload
3. **Verify Dataset**: Test the verification process
4. **Purchase Dataset**: Test marketplace functionality with USDC

## Troubleshooting

### Common Issues

1. **Network Connection Errors**
   - Verify RPC URLs are correct
   - Check if Sei network is properly configured in wallet

2. **Transaction Failures**
   - Ensure sufficient SEI for gas fees
   - Verify contract addresses are correct

3. **IPFS Upload Issues**
   - Check Web3.Storage token configuration
   - Verify network connectivity

### Support Resources

- [Sei Documentation](https://docs.sei.io/)
- [Sei Discord](https://discord.gg/sei)
- [SynthNet Documentation](./README.md)

## Next Steps

1. **DeSci Integration**: Implement scientific dataset metadata standards
2. **AI Agent Features**: Add automated dataset generation and verification
3. **Research Collaboration**: Implement multi-contributor dataset creation
4. **Citation Tracking**: Add academic citation and attribution features

## Contract Addresses

### Sei Mainnet
- SynthNet: `TBD`
- SynthNetDatasetNFT: `TBD`
- SynthNetVerifier: `TBD`
- USDC: `0x3894085Ef7Ff0f0aeDf52E2A2704928d259C2fc4`

### Sei Testnet
- SynthNet: `TBD`
- SynthNetDatasetNFT: `TBD`
- SynthNetVerifier: `TBD`
- USDC: `TBD`

*Contract addresses will be updated after deployment.*