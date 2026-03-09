import { useEffect, useState } from 'react'
import { useParams, Link, useNavigate } from 'react-router-dom'
import { useService, useServiceApis, useServiceContexts, useTriggerSync, useDeleteService } from '@/hooks/useServices'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { LoadingScreen } from '@/components/ui/spinner'
import { ArrowLeft, RefreshCw, AlertCircle, CheckCircle, FileText, Code, Key, Link as LinkIcon, Settings as SettingsIcon, Loader2, Trash2 } from 'lucide-react'
import { formatDateTime, timeAgo } from '@/lib/utils'

export function ServiceDetail() {
  const navigate = useNavigate()
  const { serviceName } = useParams<{ serviceName: string }>()
  const { data: service, isLoading, error, refetch: refetchService } = useService(serviceName!)
  const { data: apis, refetch: refetchApis } = useServiceApis(serviceName!)
  const { data: contexts, refetch: refetchContexts } = useServiceContexts(serviceName!)
  const triggerSync = useTriggerSync()
  const deleteService = useDeleteService()
  const [isWaitingForContext, setIsWaitingForContext] = useState(false)

  const isSyncInProgress = service?.last_sync_status === 'in_progress'
  const isGeneratingContext = isWaitingForContext || isSyncInProgress

  const handleSync = () => {
    if (serviceName) {
      setIsWaitingForContext(true)
      triggerSync.mutate(
        { serviceName, force: false },
        {
          onError: () => {
            setIsWaitingForContext(false)
          },
        }
      )
    }
  }

  const handleDelete = () => {
    if (!serviceName) return
    const confirmed = window.confirm(`Delete service '${serviceName}'? This will remove all contexts, APIs, and sync history for this service.`)
    if (!confirmed) return

    deleteService.mutate(serviceName, {
      onSuccess: () => {
        navigate('/')
      },
    })
  }

  useEffect(() => {
    if (!isGeneratingContext) {
      return
    }

    const poll = async () => {
      await Promise.all([refetchService(), refetchApis(), refetchContexts()])
    }

    poll()
    const intervalId = window.setInterval(poll, 3000)
    return () => window.clearInterval(intervalId)
  }, [isGeneratingContext, refetchService, refetchApis, refetchContexts])

  useEffect(() => {
    if (!service?.last_sync_status) {
      return
    }

    if (service.last_sync_status === 'success' || service.last_sync_status === 'failed') {
      setIsWaitingForContext(false)
    }
  }, [service?.last_sync_status])

  if (isLoading) {
    return <LoadingScreen message="Loading service details..." />
  }

  if (error || !service) {
    return (
      <div className="max-w-4xl mx-auto">
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            Service '{serviceName}' not found
          </AlertDescription>
        </Alert>
        <Link to="/" className="mt-4 inline-block">
          <Button variant="outline">
            <ArrowLeft className="h-4 w-4 mr-2" />
            Back to Dashboard
          </Button>
        </Link>
      </div>
    )
  }

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-4">
          <Link to="/">
            <Button variant="ghost" size="icon">
              <ArrowLeft className="h-5 w-5" />
            </Button>
          </Link>
          <div>
            <div className="flex items-center gap-3">
              <h2 className="text-3xl font-bold">{service.name}</h2>
              <Badge variant={service.status === 'active' ? 'success' : 'default'}>
                {service.status}
              </Badge>
            </div>
            <p className="text-muted-foreground mt-1">
              {service.description || service.user_description || 'No description'}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="destructive"
            onClick={handleDelete}
            disabled={deleteService.isPending || triggerSync.isPending}
          >
            {deleteService.isPending ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Deleting...
              </>
            ) : (
              <>
                <Trash2 className="h-4 w-4 mr-2" />
                Delete Service
              </>
            )}
          </Button>
          <Button onClick={handleSync} disabled={triggerSync.isPending || deleteService.isPending}>
            {triggerSync.isPending ? (
              <>
                <Loader2 className="h-4 w-4 mr-2 animate-spin" />
                Syncing...
              </>
            ) : (
              <>
                <RefreshCw className="h-4 w-4 mr-2" />
                Sync Now
              </>
            )}
          </Button>
        </div>
      </div>

      {/* Sync Success Message */}
      {triggerSync.isSuccess && (
        <Alert variant="success">
          <CheckCircle className="h-4 w-4" />
          <AlertDescription>
            Sync triggered successfully! Check back in a minute for updated context.
          </AlertDescription>
        </Alert>
      )}

      {isGeneratingContext && (
        <Card className="border-blue-200 bg-blue-50/60">
          <CardContent className="py-6">
            <div className="flex items-start gap-3">
              <Loader2 className="h-5 w-5 mt-0.5 animate-spin text-blue-600" />
              <div className="space-y-2">
                <p className="font-medium text-blue-900">Generating context...</p>
                <p className="text-sm text-blue-800">
                  Analyzing repository and extracting APIs, models, auth, dependencies, and config.
                  This can take a couple of minutes for larger codebases.
                </p>
                <div className="h-2 w-full overflow-hidden rounded bg-blue-200">
                  <div className="h-full w-1/3 animate-pulse rounded bg-blue-600" />
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {deleteService.isError && (
        <Alert variant="destructive">
          <AlertCircle className="h-4 w-4" />
          <AlertDescription>
            Failed to delete service. Please try again.
          </AlertDescription>
        </Alert>
      )}

      {/* Stats Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>API Endpoints</CardDescription>
            <CardTitle className="text-3xl">{service.api_count}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Dependencies</CardDescription>
            <CardTitle className="text-3xl">{service.dependency_count}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Contexts</CardDescription>
            <CardTitle className="text-3xl">{service.context_count}</CardTitle>
          </CardHeader>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardDescription>Last Sync</CardDescription>
            <div className="text-sm font-medium">
              {service.last_synced_at ? timeAgo(service.last_synced_at) : 'Never'}
            </div>
          </CardHeader>
        </Card>
      </div>

      {/* Tabs */}
      <Tabs defaultValue="overview" className="space-y-4">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="apis">APIs ({service.api_count})</TabsTrigger>
          <TabsTrigger value="contexts">Contexts ({service.context_count})</TabsTrigger>
          <TabsTrigger value="info">Info</TabsTrigger>
        </TabsList>

        <TabsContent value="overview">
          <OverviewTab service={service} />
        </TabsContent>

        <TabsContent value="apis">
          <APIsTab apis={apis || []} />
        </TabsContent>

        <TabsContent value="contexts">
          <ContextsTab contexts={contexts || []} />
        </TabsContent>

        <TabsContent value="info">
          <InfoTab service={service} />
        </TabsContent>
      </Tabs>
    </div>
  )
}

function OverviewTab({ service }: { service: any }) {
  return (
    <div className="grid gap-6">
      <Card>
        <CardHeader>
          <CardTitle>About This Service</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {service.user_description && (
            <div>
              <h4 className="text-sm font-medium mb-2">User Description</h4>
              <p className="text-sm text-muted-foreground whitespace-pre-wrap">
                {service.user_description}
              </p>
            </div>
          )}
          {service.description && (
            <div>
              <h4 className="text-sm font-medium mb-2">Auto-Generated Description</h4>
              <p className="text-sm text-muted-foreground">{service.description}</p>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Technology Stack</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-4 text-sm">
            {service.tech_stack?.languages && service.tech_stack.languages.length > 0 && (
              <div>
                <p className="font-medium mb-2">Languages</p>
                <div className="flex flex-wrap gap-2">
                  {service.tech_stack.languages.map((lang: string) => (
                    <Badge key={lang} variant="secondary">{lang}</Badge>
                  ))}
                </div>
              </div>
            )}
            {service.tech_stack?.frameworks && service.tech_stack.frameworks.length > 0 && (
              <div>
                <p className="font-medium mb-2">Frameworks</p>
                <div className="flex flex-wrap gap-2">
                  {service.tech_stack.frameworks.map((fw: string) => (
                    <Badge key={fw} variant="secondary">{fw}</Badge>
                  ))}
                </div>
              </div>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

function APIsTab({ apis }: { apis: any[] }) {
  if (!apis || apis.length === 0) {
    return (
      <Card>
        <CardContent className="py-12 text-center">
          <Code className="mx-auto h-12 w-12 text-gray-400" />
          <p className="mt-4 text-muted-foreground">No API endpoints found yet</p>
          <p className="text-sm text-muted-foreground">Trigger a sync to analyze the codebase</p>
        </CardContent>
      </Card>
    )
  }

  const getMethodColor = (method: string) => {
    switch (method.toUpperCase()) {
      case 'GET': return 'info'
      case 'POST': return 'success'
      case 'PUT':
      case 'PATCH': return 'warning'
      case 'DELETE': return 'destructive'
      default: return 'secondary'
    }
  }

  return (
    <div className="space-y-3">
      {apis.map((api: any) => (
        <Card key={api.id}>
          <CardHeader>
            <div className="flex items-center gap-3">
              <Badge variant={getMethodColor(api.method)}>
                {api.method}
              </Badge>
              <code className="text-sm font-mono">{api.path}</code>
            </div>
            {api.description && (
              <CardDescription className="mt-2">{api.description}</CardDescription>
            )}
          </CardHeader>
          {(api.auth_required || api.request_schema || api.response_schema) && (
            <CardContent className="space-y-3">
              {api.auth_required && (
                <div className="flex items-center gap-2 text-sm">
                  <Key className="h-4 w-4 text-yellow-600" />
                  <span className="font-medium">Auth:</span>
                  <span className="text-muted-foreground">{api.auth_type || 'Required'}</span>
                </div>
              )}
              {api.request_schema && (
                <div>
                  <p className="text-sm font-medium mb-1">Request Schema</p>
                  <pre className="text-xs bg-gray-50 p-3 rounded-md overflow-auto max-h-40">
                    {JSON.stringify(api.request_schema, null, 2)}
                  </pre>
                </div>
              )}
              {api.response_schema && (
                <div>
                  <p className="text-sm font-medium mb-1">Response Schema</p>
                  <pre className="text-xs bg-gray-50 p-3 rounded-md overflow-auto max-h-40">
                    {JSON.stringify(api.response_schema, null, 2)}
                  </pre>
                </div>
              )}
            </CardContent>
          )}
        </Card>
      ))}
    </div>
  )
}

function ContextsTab({ contexts }: { contexts: any[] }) {
  if (!contexts || contexts.length === 0) {
    return (
      <Card>
        <CardContent className="py-12 text-center">
          <FileText className="mx-auto h-12 w-12 text-gray-400" />
          <p className="mt-4 text-muted-foreground">No contexts generated yet</p>
          <p className="text-sm text-muted-foreground">Trigger a sync to generate contexts</p>
        </CardContent>
      </Card>
    )
  }

  const getContextIcon = (type: string) => {
    switch (type) {
      case 'overview': return FileText
      case 'apis': return Code
      case 'auth': return Key
      case 'dependencies': return LinkIcon
      case 'models': return Code
      case 'config': return SettingsIcon
      default: return FileText
    }
  }

  return (
    <div className="space-y-3">
      {contexts.map((context: any) => {
        const Icon = getContextIcon(context.context_type)
        return (
          <Card key={context.id}>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Icon className="h-5 w-5 text-blue-600" />
                  <CardTitle className="text-lg capitalize">{context.context_type}</CardTitle>
                </div>
                <Badge variant="outline">
                  {context.line_count || '?'} lines
                </Badge>
              </div>
            </CardHeader>
            <CardContent>
              <pre className="text-xs bg-gray-50 p-4 rounded-md overflow-auto max-h-96 whitespace-pre-wrap">
                {context.content}
              </pre>
            </CardContent>
          </Card>
        )
      })}
    </div>
  )
}

function InfoTab({ service }: { service: any }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Service Information</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <p className="text-muted-foreground">Repository</p>
            <a
              href={service.repository_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-blue-600 hover:underline flex items-center gap-1"
            >
              {service.repository_url.split('/').pop()}
              <LinkIcon className="h-3 w-3" />
            </a>
          </div>
          <div>
            <p className="text-muted-foreground">Team Owner</p>
            <p className="font-medium">{service.team_owner || 'Not set'}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Sync Frequency</p>
            <p className="font-medium capitalize">{service.sync_frequency}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Created</p>
            <p className="font-medium">{formatDateTime(service.created_at)}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Last Updated</p>
            <p className="font-medium">{formatDateTime(service.updated_at)}</p>
          </div>
          <div>
            <p className="text-muted-foreground">Last Commit</p>
            <p className="font-mono text-xs">{service.last_commit_sha?.substring(0, 7) || 'N/A'}</p>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
