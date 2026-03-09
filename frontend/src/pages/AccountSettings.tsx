import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { apiClient } from '@/api/client'
import { useAuthStore } from '@/store/authStore'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Button } from '@/components/ui/button'
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs'
import { Alert, AlertDescription } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Github, CheckCircle, XCircle, Loader2, ExternalLink, AlertCircle } from 'lucide-react'

export function AccountSettings() {
  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h2 className="text-3xl font-bold">Account Settings</h2>
        <p className="text-muted-foreground">Manage your account and integrations</p>
      </div>

      <Tabs defaultValue="profile" className="space-y-4">
        <TabsList>
          <TabsTrigger value="profile">Profile</TabsTrigger>
          <TabsTrigger value="integrations">Integrations</TabsTrigger>
        </TabsList>

        <TabsContent value="profile">
          <ProfileSettings />
        </TabsContent>

        <TabsContent value="integrations">
          <IntegrationsSettings />
        </TabsContent>
      </Tabs>
    </div>
  )
}

function ProfileSettings() {
  const { user } = useAuthStore()

  return (
    <Card>
      <CardHeader>
        <CardTitle>Profile Information</CardTitle>
        <CardDescription>Your account details</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <Label>Username</Label>
            <Input value={user?.username || ''} disabled />
          </div>
          <div className="space-y-2">
            <Label>Email</Label>
            <Input value={user?.email || ''} disabled />
          </div>
        </div>
        <div className="space-y-2">
          <Label>Full Name</Label>
          <Input value={user?.full_name || ''} placeholder="Not set" disabled />
        </div>
        <p className="text-sm text-muted-foreground">
          Profile editing coming soon
        </p>
      </CardContent>
    </Card>
  )
}

function IntegrationsSettings() {
  return (
    <div className="space-y-6">
      <GitHubIntegration />
      <AnthropicIntegration />
    </div>
  )
}

function GitHubIntegration() {
  const [token, setToken] = useState('')
  const [showToken, setShowToken] = useState(false)

  const { data: status, refetch } = useQuery({
    queryKey: ['github-status'],
    queryFn: () => apiClient.get('/account/github/status').then(r => r.data),
  })

  const connectMutation = useMutation({
    mutationFn: (token: string) =>
      apiClient.post('/account/github/connect', {
        github_token: token,
        test_connection: true,
      }),
    onSuccess: () => {
      setToken('')
      refetch()
    },
  })

  const disconnectMutation = useMutation({
    mutationFn: () => apiClient.delete('/account/github/disconnect'),
    onSuccess: () => refetch(),
  })

  const testMutation = useMutation({
    mutationFn: () => apiClient.post('/account/github/test'),
  })

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <Github className="h-5 w-5" />
              GitHub Integration
            </CardTitle>
            <CardDescription>
              Connect your GitHub account to access private repositories
            </CardDescription>
          </div>
          {status?.connected && (
            <Badge variant="success" className="flex items-center gap-1">
              <CheckCircle className="h-3 w-3" />
              Connected
            </Badge>
          )}
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {status?.connected ? (
          <div className="space-y-4">
            <Alert variant="success">
              <CheckCircle className="h-4 w-4" />
              <AlertDescription>
                <div className="font-medium">Connected as @{status.username}</div>
                <div className="text-xs mt-1">
                  Connected on {new Date(status.connected_at).toLocaleDateString()}
                </div>
              </AlertDescription>
            </Alert>

            {testMutation.isSuccess && (
              <Alert variant="success">
                <CheckCircle className="h-4 w-4" />
                <AlertDescription>
                  <div className="font-medium">{testMutation.data?.data.message}</div>
                  {testMutation.data?.data.details && (
                    <div className="text-xs mt-1">
                      Access to {testMutation.data.data.details.accessible_repos} repositories
                    </div>
                  )}
                </AlertDescription>
              </Alert>
            )}

            {testMutation.isError && (
              <Alert variant="destructive">
                <XCircle className="h-4 w-4" />
                <AlertDescription>
                  Connection test failed. Please reconnect your GitHub account.
                </AlertDescription>
              </Alert>
            )}

            <div className="flex gap-2">
              <Button
                variant="outline"
                onClick={() => testMutation.mutate()}
                disabled={testMutation.isPending}
              >
                {testMutation.isPending && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                Test Connection
              </Button>
              <Button
                variant="destructive"
                onClick={() => {
                  if (confirm('Are you sure you want to disconnect GitHub?')) {
                    disconnectMutation.mutate()
                  }
                }}
                disabled={disconnectMutation.isPending}
              >
                {disconnectMutation.isPending && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                Disconnect
              </Button>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            <Alert>
              <AlertCircle className="h-4 w-4" />
              <AlertDescription>
                Connect your GitHub account to enable private repository access for service analysis.
              </AlertDescription>
            </Alert>

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Label htmlFor="github-token">Personal Access Token</Label>
                <a
                  href="https://github.com/settings/tokens"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-primary hover:underline flex items-center gap-1"
                >
                  Generate token <ExternalLink className="h-3 w-3" />
                </a>
              </div>
              <div className="flex gap-2">
                <Input
                  id="github-token"
                  type={showToken ? 'text' : 'password'}
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  placeholder="ghp_..."
                  className="font-mono text-sm"
                />
                <Button
                  variant="outline"
                  onClick={() => setShowToken(!showToken)}
                  type="button"
                >
                  {showToken ? 'Hide' : 'Show'}
                </Button>
              </div>
              <p className="text-xs text-muted-foreground">
                <strong>Required permissions:</strong> Contents (read-only), Metadata (read-only)
              </p>
            </div>

            <Button
              onClick={() => connectMutation.mutate(token)}
              disabled={!token || connectMutation.isPending}
              className="w-full sm:w-auto"
            >
              {connectMutation.isPending && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              Connect GitHub
            </Button>

            {connectMutation.isError && (
              <Alert variant="destructive">
                <XCircle className="h-4 w-4" />
                <AlertDescription>
                  {(connectMutation.error as any)?.response?.data?.detail || 'Failed to connect. Please check your token.'}
                </AlertDescription>
              </Alert>
            )}

            {connectMutation.isSuccess && (
              <Alert variant="success">
                <CheckCircle className="h-4 w-4" />
                <AlertDescription>
                  Successfully connected to GitHub! You can now access private repositories.
                </AlertDescription>
              </Alert>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

function AnthropicIntegration() {
  const { user } = useAuthStore()

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <div>
            <CardTitle>Anthropic API (Optional)</CardTitle>
            <CardDescription>
              Use your own Anthropic API key for personalized usage tracking
            </CardDescription>
          </div>
          {user?.has_anthropic_key && (
            <Badge variant="success" className="flex items-center gap-1">
              <CheckCircle className="h-3 w-3" />
              Configured
            </Badge>
          )}
        </div>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-muted-foreground">
          The system will use the global API key if you don't configure your own. Personal key configuration coming soon.
        </p>
      </CardContent>
    </Card>
  )
}
