// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "@openzeppelin/contracts/token/ERC721/extensions/ERC721URIStorage.sol";
import "@openzeppelin/contracts/access/Ownable.sol";
import "@openzeppelin/contracts/utils/cryptography/ECDSA.sol";

/**
 * @title SynthexiaDatasetNFT
 * @dev NFT contract for representing ownership and access to datasets
 */
contract SynthexiaDatasetNFT is ERC721URIStorage, Ownable {
    // Main Synthexia contract address
    address public synthexia;
    
    // Mapping from token ID to dataset ID
    mapping(uint256 => uint256) public datasetId;
    
    // Events
    event DatasetNFTMinted(uint256 indexed tokenId, uint256 indexed datasetId, address owner);
    
    // Errors
    error OnlySynthexia();
    error DatasetNFTAlreadyExists();

    /**
     * @dev Modifier to restrict function calls to the Synthexia contract
     */
    modifier onlySynthexia() {
        if (msg.sender != synthexia) revert OnlySynthexia();
        _;
    }

    /**
     * @dev Constructor
     * @param _synthexia Address of the main Synthexia contract
     */
    constructor(address _synthexia) ERC721("Synthexia Dataset", "SDSET") Ownable(msg.sender) {
        synthexia = _synthexia;
    }

    /**
     * @dev Mint a new dataset NFT (can only be called by the Synthexia contract)
     * @param to Address to mint the NFT to
     * @param _datasetId ID of the dataset this NFT represents
     * @param metadataURI URI for the NFT metadata
     * @return tokenId ID of the newly minted NFT
     */
    function mintDatasetNFT(
        address to,
        uint256 _datasetId,
        string calldata metadataURI
    ) external onlySynthexia returns (uint256) {
        uint256 tokenId = uint256(keccak256(abi.encodePacked(_datasetId, to, block.timestamp)));
        
        _mint(to, tokenId);
        _setTokenURI(tokenId, metadataURI);
        
        datasetId[tokenId] = _datasetId;
        
        emit DatasetNFTMinted(tokenId, _datasetId, to);
        
        return tokenId;
    }

    /**
     * @dev Get the dataset ID associated with an NFT
     * @param tokenId ID of the NFT
     * @return Dataset ID
     */
    function getDatasetId(uint256 tokenId) external view returns (uint256) {
        return datasetId[tokenId];
    }

    /**
     * @dev Update the Synthexia contract address (only owner)
     * @param _synthexia New Synthexia contract address
     */
    function setSynthexia(address _synthexia) external onlyOwner {
        synthexia = _synthexia;
    }
}
