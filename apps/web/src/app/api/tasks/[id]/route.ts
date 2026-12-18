import { NextRequest, NextResponse } from 'next/server'

const BACKEND_URL = process.env.VYOM_BACKEND_URL || 'http://localhost:8080'

export async function GET(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  try {
    const authHeader = request.headers.get('Authorization') || ''

    const response = await fetch(`${BACKEND_URL}/api/tasks/${params.id}`, {
      headers: {
        'Authorization': authHeader,
      },
    })

    if (!response.ok) {
      return NextResponse.json({ error: 'Task not found' }, { status: response.status })
    }

    const data = await response.json()
    return NextResponse.json(data)
  } catch (error) {
    console.error('Task GET error:', error)
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 })
  }
}

export async function DELETE(
  request: NextRequest,
  { params }: { params: { id: string } }
) {
  try {
    const authHeader = request.headers.get('Authorization') || ''

    const response = await fetch(`${BACKEND_URL}/api/tasks/${params.id}`, {
      method: 'DELETE',
      headers: {
        'Authorization': authHeader,
      },
    })

    if (!response.ok) {
      return NextResponse.json({ error: 'Failed to delete task' }, { status: response.status })
    }

    return NextResponse.json({ deleted: true })
  } catch (error) {
    console.error('Task DELETE error:', error)
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 })
  }
}