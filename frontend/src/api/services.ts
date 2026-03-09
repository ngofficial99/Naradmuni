import { apiClient } from './client'

export interface Service {
  id: string
  name: string
  repository_url: string
  description?: string
  user_description?: string
  tech_stack?: Record<string, any>
  team_owner?: string
  status: string
  last_synced_at?: string
  last_commit_sha?: string
  created_at: string
  updated_at: string
}

export interface ServiceDetail extends Service {
  api_count: number
  dependency_count: number
  context_count: number
  last_sync_status?: string
}

export interface ServiceCreate {
  name: string
  repository_url: string
  description?: string
  user_description?: string
  tech_stack?: Record<string, any>
  team_owner?: string
}

export const servicesApi = {
  // List all services
  list: async (params?: { page?: number; page_size?: number; search?: string; status?: string }) => {
    const response = await apiClient.get('/services', { params })
    return response.data
  },

  // Get service details
  get: async (serviceName: string): Promise<ServiceDetail> => {
    const response = await apiClient.get(`/services/${serviceName}`)
    return response.data
  },

  // Create service
  create: async (data: ServiceCreate): Promise<Service> => {
    const response = await apiClient.post('/services', data)
    return response.data
  },

  // Update service
  update: async (serviceName: string, data: Partial<ServiceCreate>): Promise<Service> => {
    const response = await apiClient.patch(`/services/${serviceName}`, data)
    return response.data
  },

  // Delete service
  delete: async (serviceName: string): Promise<void> => {
    await apiClient.delete(`/services/${serviceName}`)
  },

  // Trigger sync
  triggerSync: async (serviceName: string, force: boolean = false) => {
    const response = await apiClient.post(`/services/${serviceName}/sync`, { force })
    return response.data
  },

  // Get service APIs
  getApis: async (serviceName: string) => {
    const response = await apiClient.get(`/services/${serviceName}/apis`)
    return response.data
  },

  // Get sync history
  getSyncHistory: async (serviceName: string, limit: number = 10) => {
    const response = await apiClient.get(`/services/${serviceName}/sync-history`, {
      params: { limit },
    })
    return response.data
  },
}

export const contextsApi = {
  // Get service contexts
  get: async (serviceName: string, contextType?: string) => {
    const response = await apiClient.get(`/contexts/${serviceName}`, {
      params: { context_type: contextType },
    })
    return response.data
  },

  // Query contexts
  query: async (query: string, serviceName?: string) => {
    const response = await apiClient.post('/contexts/query', {
      query,
      service_name: serviceName,
    })
    return response.data
  },
}

export const dependenciesApi = {
  // Get service dependencies
  get: async (serviceName: string) => {
    const response = await apiClient.get(`/dependencies/${serviceName}`)
    return response.data
  },

  // Get dependency graph
  getGraph: async (serviceName: string, depth: number = 2) => {
    const response = await apiClient.get(`/dependencies/${serviceName}/graph`, {
      params: { depth },
    })
    return response.data
  },
}

export const chatApi = {
  // Create session
  createSession: async (userId?: string) => {
    const response = await apiClient.post('/chat/sessions', { user_id: userId })
    return response.data
  },

  // Get session
  getSession: async (sessionId: string) => {
    const response = await apiClient.get(`/chat/sessions/${sessionId}`)
    return response.data
  },

  // Send message (non-streaming)
  sendMessage: async (content: string, sessionId?: string) => {
    const response = await apiClient.post('/chat/message', {
      content,
      session_id: sessionId,
    })
    return response.data
  },
}
