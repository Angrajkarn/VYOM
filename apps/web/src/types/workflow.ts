/** Workflow-specific types for VYOM Visual Workflow Builder */

export interface WorkflowDefinition {
  id: string;
  name: string;
  description: string;
  version: string;
  trigger: WorkflowTrigger;
  steps: WorkflowStep[];
  variables: Record<string, WorkflowVariable>;
  errorHandlers: ErrorHandler[];
  notifications: Notification[];
  createdAt: string;
  updatedAt: string;
  tags: string[];
}

export type TriggerType =
  | 'manual'
  | 'schedule'
  | 'webhook'
  | 'event'
  | 'file_watch'
  | 'api_poll';

export interface WorkflowTrigger {
  type: TriggerType;
  config: Record<string, any>;
  // Schedule
  cronExpression?: string;
  timezone?: string;
  // Webhook
  path?: string;
  secret?: string;
  // Event
  eventName?: string;
  filterExpression?: string;
  // File watch
  paths?: string[];
  // API poll
  url?: string;
  method?: string;
  headers?: Record<string, string>;
  pollIntervalMs?: number;
}

export interface WorkflowStep {
  id: string;
  type: StepType;
  label: string;
  description?: string;
  dependsOn: string[];
  parallelGroup?: string;
  config: Record<string, any>;
  inputs: Record<string, InputMapping>;
  outputs: Record<string, OutputDefinition>;
  errorHandler?: string;
  retryPolicy?: RetryPolicy;
  timeoutSeconds?: number;
  requiresApproval?: boolean;
  position?: { x: number; y: number };
}

export type StepType =
  | 'trigger'
  | 'tool'
  | 'condition'
  | 'loop'
  | 'parallel'
  | 'variable'
  | 'transform'
  | 'notification'
  | 'approval'
  | 'subworkflow';

export interface InputMapping {
  source: InputSource;
  path?: string; // JSONPath for extracting from source
  defaultValue?: any;
  required?: boolean;
}

export type InputSourceType =
  | 'static'
  | 'variable'
  | 'step_output'
  | 'trigger_payload'
  | 'workflow_variable';

export interface InputSource {
  type: InputSourceType;
  sourceId?: string; // variable name, step ID, etc.
  path?: string; // JSONPath within source
}

export interface OutputDefinition {
  name: string;
  type: 'string' | 'number' | 'boolean' | 'object' | 'array';
  description?: string;
  path?: string; // JSONPath to extract from step output
}

export interface RetryPolicy {
  maxRetries: number;
  baseDelayMs: number;
  maxDelayMs: number;
  backoffMultiplier: number;
  retryableErrors?: string[];
}

export interface WorkflowVariable {
  name: string;
  type: 'string' | 'number' | 'boolean' | 'object' | 'array';
  defaultValue?: any;
  scope: 'workflow' | 'global' | 'local';
  description?: string;
  required?: boolean;
  validation?: {
    pattern?: string;
    min?: number;
    max?: number;
    enum?: any[];
  };
}

export interface ErrorHandler {
  id: string;
  stepIds: string[]; // Steps this handler applies to
  type: 'retry' | 'skip' | 'fallback' | 'alert' | 'compensate';
  config: {
    maxRetries?: number;
    fallbackStepId?: string;
    alertChannels?: string[];
    compensationSteps?: string[];
  };
}

export interface Notification {
  id: string;
  trigger: 'on_start' | 'on_complete' | 'on_failure' | 'on_approval' | 'on_retry';
  channels: NotificationChannel[];
  template: string;
  recipients: string[];
}

export interface NotificationChannel {
  type: 'email' | 'slack' | 'webhook' | 'push' | 'sms';
  config: Record<string, any>;
}

export interface WorkflowExecution {
  id: string;
  workflowId: string;
  triggerId: string;
  status: ExecutionStatus;
  inputData: Record<string, any>;
  outputData?: Record<string, any>;
  variables: Record<string, any>;
  currentStepId?: string;
  completedSteps: string[];
  failedSteps: string[];
  error?: string;
  startedAt: string;
  completedAt?: string;
  durationMs?: number;
  planId?: string;
  retryCount: number;
}

export type ExecutionStatus =
  | 'pending'
  | 'running'
  | 'completed'
  | 'failed'
  | 'cancelled'
  | 'paused'
  | 'requires_approval';

export interface WorkflowTemplate {
  id: string;
  name: string;
  description: string;
  category: string;
  tags: string[];
  workflow: Omit<WorkflowDefinition, 'id' | 'createdAt' | 'updatedAt'>;
  previewImage?: string;
}