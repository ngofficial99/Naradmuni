import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { servicesApi, contextsApi, dependenciesApi } from '@/api/services'

// Services hooks
export function useServices(params?: any) {
  return useQuery({
    queryKey: ['services', params],
    queryFn: () => servicesApi.list(params),
  })
}

export function useService(serviceName: string) {
  return useQuery({
    queryKey: ['service', serviceName],
    queryFn: () => servicesApi.get(serviceName),
    enabled: !!serviceName,
  })
}

export function useCreateService() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: servicesApi.create,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['services'] })
    },
  })
}

export function useDeleteService() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: (serviceName: string) => servicesApi.delete(serviceName),
    onSuccess: (_, serviceName) => {
      queryClient.invalidateQueries({ queryKey: ['services'] })
      queryClient.removeQueries({ queryKey: ['service', serviceName] })
      queryClient.removeQueries({ queryKey: ['service-apis', serviceName] })
      queryClient.removeQueries({ queryKey: ['service-contexts', serviceName] })
      queryClient.removeQueries({ queryKey: ['service-dependencies', serviceName] })
      queryClient.removeQueries({ queryKey: ['dependency-graph', serviceName] })
    },
  })
}

export function useTriggerSync() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: ({ serviceName, force }: { serviceName: string; force?: boolean }) =>
      servicesApi.triggerSync(serviceName, force),
    onSuccess: (_, variables) => {
      queryClient.invalidateQueries({ queryKey: ['service', variables.serviceName] })
    },
  })
}

// API endpoints hooks
export function useServiceApis(serviceName: string) {
  return useQuery({
    queryKey: ['service-apis', serviceName],
    queryFn: () => servicesApi.getApis(serviceName),
    enabled: !!serviceName,
  })
}

// Contexts hooks
export function useServiceContexts(serviceName: string, contextType?: string) {
  return useQuery({
    queryKey: ['service-contexts', serviceName, contextType],
    queryFn: () => contextsApi.get(serviceName, contextType),
    enabled: !!serviceName,
  })
}

// Dependencies hooks
export function useServiceDependencies(serviceName: string) {
  return useQuery({
    queryKey: ['service-dependencies', serviceName],
    queryFn: () => dependenciesApi.get(serviceName),
    enabled: !!serviceName,
  })
}

export function useDependencyGraph(serviceName: string, depth: number = 2) {
  return useQuery({
    queryKey: ['dependency-graph', serviceName, depth],
    queryFn: () => dependenciesApi.getGraph(serviceName, depth),
    enabled: !!serviceName,
  })
}
