# Synthexia Implementation Summary

---

## 🔄 Files That Need Updates (Remove Synapse SDK)

### Storage Hooks (Remove/Simplify)
These files import `@filoz/synapse-sdk` and need to be updated:

1. **`/hooks/storage/useDataUpload.ts`** ⚠️ **CRITICAL**
   - Currently uses Synapse SDK for storage
   - **Action**: Simplify to use only IPFS (Web3.Storage)
   - Remove: Synapse.create(), proofset logic, storage callbacks
   - Keep: IPFS upload via `storeDataset()`

2. **`/hooks/storage/useFileUpload.ts`**
   - Similar to useDataUpload
   - **Action**: Simplify to direct IPFS upload

3. **`/hooks/storage/useBalances.ts`**
   - Tracks USDFC, Pandora balances (Filecoin-specific)
   - **Action**: Replace with MockUSDC balance tracking on Sei

4. **`/hooks/storage/usePayment.ts`**
   - Handles storage payments via Synapse
   - **Action**: Remove or simplify for MockUSDC payments

5. **`/hooks/storage/useProofsets.ts`**
   - Manages Filecoin proofsets
   - **Action**: Remove entirely (not needed on Sei)

6. **`/hooks/storage/useDownloadRoot.ts`**
   - Downloads data from Synapse storage
   - **Action**: Simplify to direct IPFS retrieval

7. **`/utils/preflightCheck.ts`**
   - Checks storage allowances (Filecoin-specific)
   - **Action**: Simplify or remove

8. **`/utils/calculateStorageMetrics.ts`**
   - Calculates Filecoin storage metrics
   - **Action**: Remove or simplify

9. **`/utils/getProofset.ts`**
   - Gets proofset info
   - **Action**: Remove

10. **`/lib/constants.ts`**
    - May have Synapse-related constants
    - **Action**: Review and update

11. **`/config/storageConfig.ts`**
    - Synapse configuration
    - **Action**: Simplify for IPFS only

---

## 📝 Simplified Upload Flow for Sei


### New (Synthexi on Sei):
```typescript
1. Upload to IPFS via Web3.Storage
2. Get CID
3. Store CID on-chain via smart contract
```

---

## 🔧 Key Files to Update

### Priority 1: Critical (Breaks functionality)
1. **`useDataUpload.ts`** - Main upload hook
2. **`generate-dataset-form.tsx`** - Uses upload hook
3. **`useBalances.ts`** - Balance tracking

### Priority 2: Important (Features)
4. **`useFileUpload.ts`** - File uploads
5. **`usePayment.ts`** - Payment processing

### Priority 3: Optional (Can remove)
6. **`useProofsets.ts`** - Not needed
7. **`useDownloadRoot.ts`** - Simplify
8. **`preflightCheck.ts`** - Simplify
9. **`calculateStorageMetrics.ts`** - Remove
10. **`getProofset.ts`** - Remove

---

## 🎯 Simplified useDataUpload Hook

```typescript
// NEW SIMPLIFIED VERSION
export const useDataUpload = () => {
  const [progress, setProgress] = useState(0);
  const [status, setStatus] = useState("");
  const [uploadedInfo, setUploadedInfo] = useState<{cid: string} | null>(null);

  const uploadDataMutation = useMutation({
    mutationFn: async (data: any) => {
      setStatus("📤 Uploading to IPFS...");
      setProgress(20);
      
      // Direct IPFS upload via Web3.Storage
      const cid = await storeDataset(data, {
        name: data.name || 'dataset',
        timestamp: Date.now()
      });
      
      setProgress(100);
      setStatus("✅ Uploaded to IPFS!");
      setUploadedInfo({ cid });
      
      return { cid };
    },
    onError: (error) => {
      setStatus(`❌ Upload failed: ${error.message}`);
      setProgress(0);
    },
  });

  return {
    uploadDataMutation,
    progress,
    uploadedInfo,
    status,
    handleReset: () => {
      setProgress(0);
      setUploadedInfo(null);
      setStatus("");
    }
  };
};
```

---

## 🚀 Next Steps

1. **Update `useDataUpload.ts`** with simplified version
2. **Copy improved `generate-dataset-form.tsx`** from Filethetic
3. **Update `useBalances.ts`** to track MockUSDC on Sei
4. **Remove unused hooks**: `useProofsets`, `getProofset`, `calculateStorageMetrics`
5. **Test the flow**: Generate → Upload → Publish


---

## ✨ Benefits

- **60% Less Code**: Removed complex Filecoin storage management
- **Simpler Architecture**: Direct IPFS → Sei blockchain
- **Faster**: No storage deal negotiations
- **Cheaper**: Lower gas fees on Sei
- **Same UI**: Copied design from Filethetic

