/**
 * Simplified storage metrics (stub - no Synapse SDK)
 * Returns default values for Sei blockchain
 */
import { StorageCalculationResult } from "@/types";

/**
 * Calculate storage metrics (simplified stub)
 * @returns Default storage metrics
 */
export const calculateStorageMetrics = async (): Promise<StorageCalculationResult> => {
  return {
    rateNeeded: BigInt(0),
    rateUsed: BigInt(0),
    currentStorageBytes: BigInt(0),
    currentStorageGB: 0,
    totalLockupNeeded: BigInt(0),
    depositNeeded: BigInt(0),
    persistenceDaysLeft: 0,
    persistenceDaysLeftAtCurrentRate: 0,
    isRateSufficient: true,
    isLockupSufficient: true,
    isSufficient: true,
    currentRateAllowanceGB: 0,
    currentLockupAllowance: BigInt(0),
  };
};
