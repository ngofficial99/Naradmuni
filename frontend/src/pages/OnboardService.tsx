import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useCreateService } from '@/hooks/useServices'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Label } from '@/components/ui/label'
import { Button } from '@/components/ui/button'
import { Alert, AlertDescription } from '@/components/ui/alert'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Loader2, CheckCircle, AlertCircle, ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

export function OnboardService() {
  const navigate = useNavigate()
  const createService = useCreateService()

  const [formData, setFormData] = useState({
    name: '',
    repository_url: '',
    description: '',
    user_description: '',
    team_owner: '',
    sync_frequency: 'daily',
  })

  const [errors, setErrors] = useState<Record<string, string>>({})

  const validateForm = () => {
    const newErrors: Record<string, string> = {}

    if (!formData.name.trim()) {
      newErrors.name = 'Service name is required'
    }

    if (!formData.repository_url.trim()) {
      newErrors.repository_url = 'Repository URL is required'
    } else if (!formData.repository_url.startsWith('https://github.com')) {
      newErrors.repository_url = 'Must be a valid GitHub repository URL'
    }

    setErrors(newErrors)
    return Object.keys(newErrors).length === 0
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()

    if (!validateForm()) {
      return
    }

    createService.mutate(formData, {
      onSuccess: (data) => {
        // Navigate to the new service detail page
        navigate(`/services/${data.name}`)
      },
    })
  }

  const handleChange = (field: string, value: string) => {
    setFormData({ ...formData, [field]: value })
    // Clear error for this field
    if (errors[field]) {
      setErrors({ ...errors, [field]: '' })
    }
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <Link to="/">
          <Button variant="ghost" size="icon">
            <ArrowLeft className="h-5 w-5" />
          </Button>
        </Link>
        <div>
          <h2 className="text-3xl font-bold">Add Service</h2>
          <p className="text-muted-foreground">
            Onboard a new microservice for context analysis
          </p>
        </div>
      </div>

      {/* Form */}
      <form onSubmit={handleSubmit}>
        <Card>
          <CardHeader>
            <CardTitle>Service Information</CardTitle>
            <CardDescription>
              Provide details about the microservice. The system will automatically analyze the codebase.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            {/* Success/Error Messages */}
            {createService.isSuccess && (
              <Alert variant="success">
                <CheckCircle className="h-4 w-4" />
                <AlertDescription>
                  Service created successfully! Redirecting...
                </AlertDescription>
              </Alert>
            )}

            {createService.isError && (
              <Alert variant="destructive">
                <AlertCircle className="h-4 w-4" />
                <AlertDescription>
                  {(createService.error as any)?.response?.data?.detail || 'Failed to create service'}
                </AlertDescription>
              </Alert>
            )}

            {/* Service Name */}
            <div className="space-y-2">
              <Label htmlFor="name">
                Service Name <span className="text-red-500">*</span>
              </Label>
              <Input
                id="name"
                value={formData.name}
                onChange={(e) => handleChange('name', e.target.value)}
                placeholder="e.g., canon, user-service, payment-gateway"
                disabled={createService.isPending}
              />
              {errors.name && (
                <p className="text-sm text-red-600">{errors.name}</p>
              )}
              <p className="text-xs text-muted-foreground">
                Use lowercase with hyphens (e.g., my-service)
              </p>
            </div>

            {/* Repository URL */}
            <div className="space-y-2">
              <Label htmlFor="repository_url">
                GitHub Repository URL <span className="text-red-500">*</span>
              </Label>
              <Input
                id="repository_url"
                value={formData.repository_url}
                onChange={(e) => handleChange('repository_url', e.target.value)}
                placeholder="https://github.com/zeotap/my-service"
                disabled={createService.isPending}
              />
              {errors.repository_url && (
                <p className="text-sm text-red-600">{errors.repository_url}</p>
              )}
              <p className="text-xs text-muted-foreground">
                Private repositories require GitHub integration in Account Settings
              </p>
            </div>

            {/* User Description */}
            <div className="space-y-2">
              <Label htmlFor="user_description">
                Your Description (Recommended)
              </Label>
              <Textarea
                id="user_description"
                value={formData.user_description}
                onChange={(e) => handleChange('user_description', e.target.value)}
                placeholder="Describe what this service does, its main features, and how it fits in your architecture. This helps Claude better understand the service."
                rows={4}
                disabled={createService.isPending}
              />
              <p className="text-xs text-muted-foreground">
                This description helps Claude better understand and analyze the service
              </p>
            </div>

            {/* Team Owner */}
            <div className="space-y-2">
              <Label htmlFor="team_owner">Team Owner</Label>
              <Input
                id="team_owner"
                value={formData.team_owner}
                onChange={(e) => handleChange('team_owner', e.target.value)}
                placeholder="e.g., Platform Team, Data Team"
                disabled={createService.isPending}
              />
              <p className="text-xs text-muted-foreground">
                Which team owns and maintains this service
              </p>
            </div>

            {/* Sync Frequency */}
            <div className="space-y-2">
              <Label htmlFor="sync_frequency">Sync Frequency</Label>
              <Select
                value={formData.sync_frequency}
                onValueChange={(value) => handleChange('sync_frequency', value)}
                disabled={createService.isPending}
              >
                <SelectTrigger id="sync_frequency">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="hourly">
                    Hourly - For actively developed services
                  </SelectItem>
                  <SelectItem value="daily">
                    Daily - Recommended for most services
                  </SelectItem>
                  <SelectItem value="weekly">
                    Weekly - For stable services
                  </SelectItem>
                  <SelectItem value="manual">
                    Manual - Only sync when requested
                  </SelectItem>
                </SelectContent>
              </Select>
              <p className="text-xs text-muted-foreground">
                How often to check GitHub for updates. Choose lower frequency for rarely updated services to save resources.
              </p>
            </div>

            {/* Actions */}
            <div className="flex gap-3 pt-4">
              <Button
                type="submit"
                disabled={createService.isPending}
              >
                {createService.isPending ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Creating & Analyzing...
                  </>
                ) : (
                  'Create Service'
                )}
              </Button>
              <Link to="/">
                <Button variant="outline" type="button" disabled={createService.isPending}>
                  Cancel
                </Button>
              </Link>
            </div>

            {createService.isPending && (
              <Alert>
                <Loader2 className="h-4 w-4 animate-spin" />
                <AlertDescription>
                  Creating service and starting initial analysis. This may take 30-60 seconds...
                </AlertDescription>
              </Alert>
            )}
          </CardContent>
        </Card>
      </form>
    </div>
  )
}
