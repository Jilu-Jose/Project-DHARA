import { useQuery } from '@tanstack/react-query';
import { api } from './client';
import type { Horizon } from './types';

export const useStatus = () =>
  useQuery({ queryKey: ['status'], queryFn: api.status, refetchInterval: 60_000, staleTime: 30_000 });
export const useDataSources = () => useQuery({ queryKey: ['data-sources'], queryFn: api.dataSources, refetchInterval: 120_000 });
export const useSubbasins = () => useQuery({ queryKey: ['subbasins'], queryFn: api.subbasins, staleTime: 10 * 60_000 });
export const useLatest = (h: Horizon) => useQuery({ queryKey: ['latest', h], queryFn: () => api.latest(h), refetchInterval: 120_000 });
export const useSubbasinDetail = (id: string | undefined) =>
  useQuery({ queryKey: ['subbasin', id], queryFn: () => api.subbasin(id as string), enabled: !!id });
export const useMetrics = () => useQuery({ queryKey: ['metrics'], queryFn: api.metrics, staleTime: 5 * 60_000 });
