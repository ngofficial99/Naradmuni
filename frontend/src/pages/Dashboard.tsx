import { Link } from 'react-router-dom'
import { useServices } from '@/hooks/useServices'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { LoadingScreen } from '@/components/ui/spinner'
import { Clock, GitBranch, AlertCircle, Plus, Server, Box } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { timeAgo } from '@/lib/utils'

export function Dashboard() {
  const { data, isLoading, error } = useServices({ page: 1, page_size: 50 })

  if (isLoading) {
    return <LoadingScreen message="Loading services..." />
  }

  if (error) {
    return (
      <Alert variant="destructive">
        <AlertCircle className="h-4 w-4" />
        <AlertDescription>
          Failed to load services. Please try again later.
        </AlertDescription>
      </Alert>
    )
  }

  const services = data?.services || []

  return (
    <div className="space-y-6">
      {/* Header with Stats */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold text-gray-900">Microservices</h2>
          <p className="mt-1 text-sm text-gray-600">
            {services.length} service{services.length !== 1 ? 's' : ''} registered
          </p>
        </div>
        <Link to="/onboard">
          <Button>
            <Plus className="h-4 w-4 mr-2" />
            Add Service
          </Button>
        </Link>
      </div>

      {/* Stats Cards */}
      {services.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Total Services</CardDescription>
              <CardTitle className="text-3xl">{services.length}</CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Active Services</CardDescription>
              <CardTitle className="text-3xl">
                {services.filter((s: any) => s.status === 'active').length}
              </CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Synced Today</CardDescription>
              <CardTitle className="text-3xl">
                {services.filter((s: any) => {
                  if (!s.last_synced_at) return false
                  const diff = Date.now() - new Date(s.last_synced_at).getTime()
                  return diff < 24 * 60 * 60 * 1000
                }).length}
              </CardTitle>
            </CardHeader>
          </Card>
          <Card>
            <CardHeader className="pb-2">
              <CardDescription>Need Attention</CardDescription>
              <CardTitle className="text-3xl">
                {services.filter((s: any) => !s.last_synced_at).length}
              </CardTitle>
            </CardHeader>
          </Card>
        </div>
      )}

      {/* Services Grid */}
      {services.length === 0 ? (
        <div className="text-center py-12 bg-white rounded-lg border-2 border-dashed border-gray-300">
          <Server className="mx-auto h-12 w-12 text-gray-400" />
          <h3 className="mt-2 text-lg font-medium text-gray-900">No services yet</h3>
          <p className="mt-1 text-sm text-gray-600">Get started by onboarding your first service</p>
          <div className="mt-6">
            <Link to="/onboard">
              <Button>
                <Plus className="h-4 w-4 mr-2" />
                Add Service
              </Button>
            </Link>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {services.map((service: any) => (
            <Link key={service.id} to={`/services/${service.name}`}>
              <Card className="h-full hover:shadow-lg transition-all duration-200 hover:border-blue-300 cursor-pointer">
                <CardHeader>
                  <div className="flex items-center justify-between mb-2">
                    <CardTitle className="text-lg">{service.name}</CardTitle>
                    <Badge variant={service.status === 'active' ? 'success' : 'default'}>
                      {service.status}
                    </Badge>
                  </div>
                  <CardDescription className="line-clamp-2">
                    {service.description || service.user_description || 'No description'}
                  </CardDescription>
                </CardHeader>

                <CardContent>
                  <div className="space-y-3">
                    {/* Tech Stack */}
                    {service.tech_stack?.languages && service.tech_stack.languages.length > 0 && (
                      <div className="flex items-center text-xs text-gray-600">
                        <GitBranch className="h-4 w-4 mr-2 text-gray-400" />
                        {service.tech_stack.languages[0]}
                        {service.tech_stack.frameworks && service.tech_stack.frameworks.length > 0 && (
                          <span className="mx-1">•</span>
                        )}
                        {service.tech_stack.frameworks?.[0]}
                      </div>
                    )}

                    {/* Last Sync */}
                    {service.last_synced_at ? (
                      <div className="flex items-center text-xs text-gray-600">
                        <Clock className="h-4 w-4 mr-2 text-gray-400" />
                        Synced {timeAgo(service.last_synced_at)}
                      </div>
                    ) : (
                      <div className="flex items-center text-xs text-yellow-600">
                        <AlertCircle className="h-4 w-4 mr-2" />
                        Never synced
                      </div>
                    )}

                    {/* Team */}
                    {service.team_owner && (
                      <div className="flex items-center text-xs text-gray-600">
                        <Box className="h-4 w-4 mr-2 text-gray-400" />
                        {service.team_owner}
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
