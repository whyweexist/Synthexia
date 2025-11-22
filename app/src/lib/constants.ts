/**
 * Constants for SynthNet on Sei blockchain
 */

// Placeholder contract addresses - update after deployment
export const CONTRACT_ADDRESSES = {
  SYNTHNET: {
    devnet: "0x0000000000000000000000000000000000000000",
    testnet: "0x0000000000000000000000000000000000000000",
    mainnet: "0x0000000000000000000000000000000000000000",
  },
  MOCK_USDC: {
    devnet: "0x0000000000000000000000000000000000000000",
    testnet: "0x0000000000000000000000000000000000000000",
    mainnet: "0x0000000000000000000000000000000000000000",
  },
};

export const getSynthNetAddress = (network: "devnet" | "testnet" | "mainnet") => {
  return CONTRACT_ADDRESSES.SYNTHNET[network];
};

export const getMockUSDCAddress = (network: "devnet" | "testnet" | "mainnet") => {
  return CONTRACT_ADDRESSES.MOCK_USDC[network];
};

export const MAX_UINT256 = 2n ** 256n - 1n;

export const DATASET_CREATION_FEE = BigInt(0.01 * 10 ** 18); // 0.01 SEI