
// Sei Mainnet Configuration
export const seiMainnet = {
    id: 1329,
    name: 'Sei',
    nativeCurrency: {
        decimals: 18,
        name: 'Sei',
        symbol: 'SEI',
    },
    rpcUrls: {
        default: { 
            http: ['https://evm-rpc.sei-apis.com'],
            webSocket: ['wss://evm-ws.sei-apis.com']
        },
        public: { 
            http: ['https://evm-rpc.sei-apis.com'],
            webSocket: ['wss://evm-ws.sei-apis.com']
        },
    },
    blockExplorers: {
        default: {
            name: 'Seitrace',
            url: 'https://seitrace.com',
            apiUrl: 'https://seitrace.com/api',
        },
        seiScan: {
            name: 'SeiScan',
            url: 'https://www.seiscan.app/pacific-1',
        },
    },
    testnet: false,
} as const;

// Sei Testnet Configuration
export const seiTestnet = {
    id: 713715,
    name: 'Sei Atlantic 2',
    nativeCurrency: {
        decimals: 18,
        name: 'Sei',
        symbol: 'SEI',
    },
    rpcUrls: {
        default: { 
            http: ['https://evm-rpc-testnet.sei-apis.com'],
            webSocket: ['wss://evm-ws-testnet.sei-apis.com']
        },
        public: { 
            http: ['https://evm-rpc-testnet.sei-apis.com'],
            webSocket: ['wss://evm-ws-testnet.sei-apis.com']
        },
    },
    blockExplorers: {
        default: {
            name: 'Seitrace Testnet',
            url: 'https://seitrace.com/?chain=atlantic-2',
            apiUrl: 'https://seitrace.com/api',
        },
    },
    testnet: true,
} as const;

// Legacy Agent Chain (kept for reference)
export const agentChain = {
    id: 1313161584,
    name: 'The Agent Chain',
    nativeCurrency: {
        decimals: 18,
        name: 'Ether',
        symbol: 'ETH',
    },
    rpcUrls: {
        default: { http: ['https://rpc-0x4e454170.aurora-cloud.dev'] },
    },
    blockExplorers: {
        default: {
            name: 'Agent Chain Explorer',
            url: 'https://explorer.0x4e454170.aurora-cloud.dev',
            apiUrl: 'https://explorer.0x4e454170.aurora-cloud.dev/api',
        },
    },
    testnet: false,
} as const;