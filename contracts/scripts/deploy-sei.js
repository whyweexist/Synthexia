const { ethers } = require("hardhat");
const fs = require("fs");
const path = require("path");

async function main() {
    const [deployer] = await ethers.getSigners();
    console.log("Deploying contracts with the account:", deployer.address);

    const balance = await ethers.provider.getBalance(deployer.address);
    console.log("Account balance:", ethers.formatEther(balance), "SEI");

    const network = await ethers.provider.getNetwork();
    console.log("Network:", network.name, "Chain ID:", network.chainId.toString());

    // Deploy MockUSDC first
    console.log("\nDeploying MockUSDC...");
    const MockUSDC = await ethers.getContractFactory("MockUSDC");
    const mockUSDC = await MockUSDC.deploy();
    await mockUSDC.waitForDeployment();
    const mockUSDCAddress = await mockUSDC.getAddress();
    console.log("MockUSDC deployed to:", mockUSDCAddress);

    // Deploy SynthNet contract
    console.log("\nDeploying SynthNet...");
    const SynthNet = await ethers.getContractFactory("SynthNet");
    const synthnet = await SynthNet.deploy(mockUSDCAddress, deployer.address);
    await synthnet.waitForDeployment();
    const synthnetAddress = await synthnet.getAddress();
    console.log("SynthNet deployed to:", synthnetAddress);

    // Deploy SynthNetDatasetNFT contract
    console.log("\nDeploying SynthNetDatasetNFT...");
    const SynthNetDatasetNFT = await ethers.getContractFactory("SynthNetDatasetNFT");
    const synthnetDatasetNFT = await SynthNetDatasetNFT.deploy(synthnetAddress);
    await synthnetDatasetNFT.waitForDeployment();
    const synthnetDatasetNFTAddress = await synthnetDatasetNFT.getAddress();
    console.log("SynthNetDatasetNFT deployed to:", synthnetDatasetNFTAddress);

    // Deploy SynthNetVerifier contract
    console.log("\nDeploying SynthNetVerifier...");
    const SynthNetVerifier = await ethers.getContractFactory("SynthNetVerifier");
    const synthnetVerifier = await SynthNetVerifier.deploy(synthnetAddress);
    await synthnetVerifier.waitForDeployment();
    const synthnetVerifierAddress = await synthnetVerifier.getAddress();
    console.log("SynthNetVerifier deployed to:", synthnetVerifierAddress);

    // Save deployment info
    const deploymentInfo = {
        chainId: network.chainId.toString(),
        name: network.name === "unknown" ? `Sei ${network.chainId}` : network.name,
        synthnet: synthnetAddress,
        synthnetDatasetNFT: synthnetDatasetNFTAddress,
        synthnetVerifier: synthnetVerifierAddress,
        usdc: mockUSDCAddress,
        deployer: deployer.address,
        deploymentTimestamp: new Date().toISOString()
    };

    // Determine deployment file name based on chain ID
    let deploymentFileName;
    if (network.chainId.toString() === "1329") {
        deploymentFileName = "seiMainnet.json";
    } else if (network.chainId.toString() === "713715") {
        deploymentFileName = "seiTestnet.json";
    } else {
        deploymentFileName = `sei-${network.chainId}.json`;
    }

    // Save to both contracts and app deployment directories
    const contractsDeploymentPath = path.join(__dirname, "..", "deployments", deploymentFileName);
    const appDeploymentPath = path.join(__dirname, "..", "..", "app", "src", "deployments", deploymentFileName);

    // Create directories if they don't exist
    const contractsDeploymentDir = path.dirname(contractsDeploymentPath);
    const appDeploymentDir = path.dirname(appDeploymentPath);

    if (!fs.existsSync(contractsDeploymentDir)) {
        fs.mkdirSync(contractsDeploymentDir, { recursive: true });
    }
    if (!fs.existsSync(appDeploymentDir)) {
        fs.mkdirSync(appDeploymentDir, { recursive: true });
    }

    // Write deployment files
    fs.writeFileSync(contractsDeploymentPath, JSON.stringify(deploymentInfo, null, 2));
    fs.writeFileSync(appDeploymentPath, JSON.stringify(deploymentInfo, null, 2));

    console.log(`\nDeployment info saved to:`);
    console.log(`- ${contractsDeploymentPath}`);
    console.log(`- ${appDeploymentPath}`);

    console.log("\nDeployment Summary:");
    console.log("==================");
    console.log(`SynthNet: ${synthnetAddress}`);
    console.log(`SynthNetDatasetNFT: ${synthnetDatasetNFTAddress}`);
    console.log(`SynthNetVerifier: ${synthnetVerifierAddress}`);
    console.log(`MockUSDC: ${mockUSDCAddress}`);
    console.log(`Deployer: ${deployer.address}`);
    console.log(`Network: ${network.name} (${network.chainId})`);

    // Verify contracts if we're on a supported network
    if (network.chainId.toString() === "1329" || network.chainId.toString() === "713715") {
        console.log("\nNote: To verify contracts on Seitrace, use the following commands:");
        console.log(`npx hardhat verify --network ${network.name} ${mockUSDCAddress}`);
        console.log(`npx hardhat verify --network ${network.name} ${synthnetAddress} "${mockUSDCAddress}" "${deployer.address}"`);
        console.log(`npx hardhat verify --network ${network.name} ${synthnetDatasetNFTAddress} "${synthnetAddress}"`);
        console.log(`npx hardhat verify --network ${network.name} ${synthnetVerifierAddress} "${synthnetAddress}"`);
    }
}

main()
    .then(() => process.exit(0))
    .catch((error) => {
        console.error(error);
        process.exit(1);
    });