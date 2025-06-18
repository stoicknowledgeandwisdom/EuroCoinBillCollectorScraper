"""
CRM API Router - Customer Relationship Management endpoints
"""

from fastapi import APIRouter, HTTPException, Depends, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import logging
from pydantic import BaseModel, Field
from enum import Enum
import io
import csv
import json

from ...models.contact import Contact, ContactType, ContactSource
from ...crm.contact_manager import ContactManager
from ...crm.lead_scorer import LeadScorer
from ...crm.segmentation_engine import SegmentationEngine
from ...crm.gdpr.consent_manager import ConsentManager

router = APIRouter()
logger = logging.getLogger(__name__)


class ContactStatus(str, Enum):
    """Contact status options"""
    NEW = "new"
    CONTACTED = "contacted"
    ENGAGED = "engaged"
    QUALIFIED = "qualified"
    CONVERTED = "converted"
    UNSUBSCRIBED = "unsubscribed"
    BLOCKED = "blocked"


class ContactUpdate(BaseModel):
    """Model for updating contact information"""
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    country: Optional[str] = None
    region: Optional[str] = None
    contact_type: Optional[ContactType] = None
    status: Optional[ContactStatus] = None
    tags: Optional[List[str]] = None
    notes: Optional[str] = None
    custom_fields: Optional[Dict[str, Any]] = None


class ContactCreate(BaseModel):
    """Model for creating new contacts"""
    name: str = Field(..., min_length=2, max_length=100)
    email: Optional[str] = Field(None, regex=r'^[^@]+@[^@]+\.[^@]+$')
    phone: Optional[str] = None
    company: Optional[str] = None
    country: str = Field(..., min_length=2, max_length=50)
    region: Optional[str] = None
    contact_type: ContactType = ContactType.PROSPECT
    source: ContactSource = ContactSource.MANUAL
    tags: Optional[List[str]] = Field(default_factory=list)
    notes: Optional[str] = None
    custom_fields: Optional[Dict[str, Any]] = Field(default_factory=dict)


class ContactFilter(BaseModel):
    """Model for filtering contacts"""
    contact_type: Optional[ContactType] = None
    source: Optional[ContactSource] = None
    status: Optional[ContactStatus] = None
    country: Optional[str] = None
    tags: Optional[List[str]] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    search_query: Optional[str] = None


class ContactResponse(BaseModel):
    """Response model for contact data"""
    id: str
    name: str
    email: Optional[str]
    phone: Optional[str]
    company: Optional[str]
    country: str
    region: Optional[str]
    contact_type: ContactType
    source: ContactSource
    status: ContactStatus
    lead_score: Optional[float]
    tags: List[str]
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    last_contacted: Optional[datetime]
    engagement_score: Optional[float]
    consent_status: Optional[str]
    custom_fields: Dict[str, Any]


class ContactListResponse(BaseModel):
    """Response model for contact lists"""
    contacts: List[ContactResponse]
    total: int
    page: int
    per_page: int
    has_next: bool
    has_prev: bool


class ContactStatsResponse(BaseModel):
    """Response model for contact statistics"""
    total_contacts: int
    by_type: Dict[str, int]
    by_source: Dict[str, int]
    by_status: Dict[str, int]
    by_country: Dict[str, int]
    recent_additions: int
    engagement_metrics: Dict[str, float]


@router.post("/contacts", response_model=ContactResponse)
async def create_contact(
    contact_data: ContactCreate,
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    Create a new contact
    
    Creates a new contact in the CRM system with automatic lead scoring
    and segmentation assignment.
    """
    try:
        contact_manager = ContactManager()
        
        # Create contact object
        contact = Contact(
            name=contact_data.name,
            email=contact_data.email,
            phone=contact_data.phone,
            company=contact_data.company,
            country=contact_data.country,
            region=contact_data.region,
            contact_type=contact_data.contact_type,
            source=contact_data.source,
            tags=contact_data.tags,
            notes=contact_data.notes,
            metadata=contact_data.custom_fields
        )
        
        # Save contact
        saved_contact = await contact_manager.create_contact(contact)
        
        # Calculate lead score
        lead_scorer = LeadScorer()
        lead_score = await lead_scorer.calculate_score(saved_contact)
        
        # Update lead score
        await contact_manager.update_lead_score(saved_contact.id, lead_score)
        
        return ContactResponse(
            id=str(saved_contact.id),
            name=saved_contact.name,
            email=saved_contact.email,
            phone=saved_contact.phone,
            company=saved_contact.company,
            country=saved_contact.country,
            region=saved_contact.region,
            contact_type=saved_contact.contact_type,
            source=saved_contact.source,
            status=ContactStatus.NEW,
            lead_score=lead_score,
            tags=saved_contact.tags,
            notes=saved_contact.notes,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            last_contacted=None,
            engagement_score=0.0,
            consent_status="pending",
            custom_fields=saved_contact.metadata or {}
        )
        
    except Exception as e:
        logger.error(f"Error creating contact: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create contact: {str(e)}")


@router.get("/contacts", response_model=ContactListResponse)
async def list_contacts(
    page: int = Query(default=1, ge=1, description="Page number"),
    per_page: int = Query(default=20, ge=1, le=100, description="Items per page"),
    contact_type: Optional[ContactType] = Query(default=None, description="Filter by contact type"),
    source: Optional[ContactSource] = Query(default=None, description="Filter by source"),
    status: Optional[ContactStatus] = Query(default=None, description="Filter by status"),
    country: Optional[str] = Query(default=None, description="Filter by country"),
    search: Optional[str] = Query(default=None, description="Search query"),
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    List contacts with filtering and pagination
    
    Returns a paginated list of contacts with optional filtering by various criteria.
    """
    try:
        contact_manager = ContactManager()
        
        # Build filters
        filters = ContactFilter(
            contact_type=contact_type,
            source=source,
            status=status,
            country=country,
            search_query=search
        )
        
        # Get contacts with pagination
        contacts, total = await contact_manager.list_contacts(
            filters=filters,
            page=page,
            per_page=per_page
        )
        
        # Convert to response format
        contact_responses = []
        for contact in contacts:
            contact_responses.append(
                ContactResponse(
                    id=str(contact.id),
                    name=contact.name,
                    email=contact.email,
                    phone=contact.phone,
                    company=contact.company,
                    country=contact.country,
                    region=contact.region,
                    contact_type=contact.contact_type,
                    source=contact.source,
                    status=ContactStatus.NEW,  # Would be from database
                    lead_score=contact.metadata.get("lead_score"),
                    tags=contact.tags,
                    notes=contact.notes,
                    created_at=contact.created_at or datetime.now(),
                    updated_at=contact.updated_at or datetime.now(),
                    last_contacted=contact.metadata.get("last_contacted"),
                    engagement_score=contact.metadata.get("engagement_score", 0.0),
                    consent_status=contact.metadata.get("consent_status", "pending"),
                    custom_fields=contact.metadata or {}
                )
            )
        
        return ContactListResponse(
            contacts=contact_responses,
            total=total,
            page=page,
            per_page=per_page,
            has_next=(page * per_page) < total,
            has_prev=page > 1
        )
        
    except Exception as e:
        logger.error(f"Error listing contacts: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to list contacts: {str(e)}")


@router.get("/contacts/{contact_id}", response_model=ContactResponse)
async def get_contact(
    contact_id: str,
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    Get a specific contact by ID
    
    Returns detailed information about a single contact including engagement history.
    """
    try:
        contact_manager = ContactManager()
        contact = await contact_manager.get_contact(contact_id)
        
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found")
        
        return ContactResponse(
            id=str(contact.id),
            name=contact.name,
            email=contact.email,
            phone=contact.phone,
            company=contact.company,
            country=contact.country,
            region=contact.region,
            contact_type=contact.contact_type,
            source=contact.source,
            status=ContactStatus.NEW,
            lead_score=contact.metadata.get("lead_score"),
            tags=contact.tags,
            notes=contact.notes,
            created_at=contact.created_at or datetime.now(),
            updated_at=contact.updated_at or datetime.now(),
            last_contacted=contact.metadata.get("last_contacted"),
            engagement_score=contact.metadata.get("engagement_score", 0.0),
            consent_status=contact.metadata.get("consent_status", "pending"),
            custom_fields=contact.metadata or {}
        )
        
    except Exception as e:
        logger.error(f"Error getting contact: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get contact: {str(e)}")


@router.put("/contacts/{contact_id}", response_model=ContactResponse)
async def update_contact(
    contact_id: str,
    update_data: ContactUpdate,
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    Update a contact's information
    
    Updates the specified contact with new information and recalculates lead score.
    """
    try:
        contact_manager = ContactManager()
        
        # Get existing contact
        contact = await contact_manager.get_contact(contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found")
        
        # Update fields
        update_dict = update_data.dict(exclude_unset=True)
        updated_contact = await contact_manager.update_contact(contact_id, update_dict)
        
        # Recalculate lead score if significant changes
        if any(field in update_dict for field in ['contact_type', 'country', 'tags']):
            lead_scorer = LeadScorer()
            new_score = await lead_scorer.calculate_score(updated_contact)
            await contact_manager.update_lead_score(contact_id, new_score)
            updated_contact.metadata["lead_score"] = new_score
        
        return ContactResponse(
            id=str(updated_contact.id),
            name=updated_contact.name,
            email=updated_contact.email,
            phone=updated_contact.phone,
            company=updated_contact.company,
            country=updated_contact.country,
            region=updated_contact.region,
            contact_type=updated_contact.contact_type,
            source=updated_contact.source,
            status=ContactStatus.NEW,
            lead_score=updated_contact.metadata.get("lead_score"),
            tags=updated_contact.tags,
            notes=updated_contact.notes,
            created_at=updated_contact.created_at or datetime.now(),
            updated_at=datetime.now(),
            last_contacted=updated_contact.metadata.get("last_contacted"),
            engagement_score=updated_contact.metadata.get("engagement_score", 0.0),
            consent_status=updated_contact.metadata.get("consent_status", "pending"),
            custom_fields=updated_contact.metadata or {}
        )
        
    except Exception as e:
        logger.error(f"Error updating contact: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update contact: {str(e)}")


@router.delete("/contacts/{contact_id}")
async def delete_contact(
    contact_id: str,
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    Delete a contact (GDPR compliant)
    
    Permanently removes a contact and all associated data in compliance with GDPR.
    """
    try:
        contact_manager = ContactManager()
        
        # Verify contact exists
        contact = await contact_manager.get_contact(contact_id)
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found")
        
        # GDPR compliant deletion
        await contact_manager.delete_contact(contact_id, gdpr_request=True)
        
        return {"message": f"Contact {contact_id} has been permanently deleted"}
        
    except Exception as e:
        logger.error(f"Error deleting contact: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete contact: {str(e)}")


@router.get("/contacts/stats", response_model=ContactStatsResponse)
async def get_contact_stats(
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    Get contact statistics and metrics
    
    Returns comprehensive statistics about the contact database including
    distribution by type, source, status, and engagement metrics.
    """
    try:
        contact_manager = ContactManager()
        stats = await contact_manager.get_statistics()
        
        return ContactStatsResponse(
            total_contacts=stats.get("total", 0),
            by_type=stats.get("by_type", {}),
            by_source=stats.get("by_source", {}),
            by_status=stats.get("by_status", {}),
            by_country=stats.get("by_country", {}),
            recent_additions=stats.get("recent_additions", 0),
            engagement_metrics=stats.get("engagement_metrics", {})
        )
        
    except Exception as e:
        logger.error(f"Error getting contact stats: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get contact stats: {str(e)}")


@router.post("/contacts/import")
async def import_contacts(
    file: UploadFile = File(...),
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    Import contacts from CSV file
    
    Imports contacts from a CSV file with validation and duplicate detection.
    """
    try:
        if not file.filename.endswith('.csv'):
            raise HTTPException(status_code=400, detail="Only CSV files are supported")
        
        contact_manager = ContactManager()
        
        # Read CSV content
        content = await file.read()
        csv_data = content.decode('utf-8')
        csv_reader = csv.DictReader(io.StringIO(csv_data))
        
        imported_count = 0
        errors = []
        
        for row_num, row in enumerate(csv_reader, start=2):
            try:
                # Validate and create contact
                contact_data = ContactCreate(
                    name=row.get('name', '').strip(),
                    email=row.get('email', '').strip() or None,
                    phone=row.get('phone', '').strip() or None,
                    company=row.get('company', '').strip() or None,
                    country=row.get('country', '').strip(),
                    region=row.get('region', '').strip() or None,
                    contact_type=ContactType(row.get('contact_type', 'prospect')),
                    source=ContactSource.MANUAL,
                    tags=row.get('tags', '').split(',') if row.get('tags') else [],
                    notes=row.get('notes', '').strip() or None
                )
                
                # Create contact
                contact = Contact(**contact_data.dict())
                await contact_manager.create_contact(contact)
                imported_count += 1
                
            except Exception as row_error:
                errors.append(f"Row {row_num}: {str(row_error)}")
        
        return {
            "message": f"Successfully imported {imported_count} contacts",
            "imported_count": imported_count,
            "errors": errors[:10]  # Return first 10 errors
        }
        
    except Exception as e:
        logger.error(f"Error importing contacts: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to import contacts: {str(e)}")


@router.get("/contacts/export")
async def export_contacts(
    format: str = Query(default="csv", regex="^(csv|json)$", description="Export format"),
    contact_type: Optional[ContactType] = Query(default=None, description="Filter by contact type"),
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    Export contacts to CSV or JSON
    
    Exports all contacts or filtered subset to the specified format.
    """
    try:
        contact_manager = ContactManager()
        
        # Build filters
        filters = ContactFilter(contact_type=contact_type)
        
        # Get all contacts (no pagination for export)
        contacts, _ = await contact_manager.list_contacts(
            filters=filters,
            page=1,
            per_page=10000  # Large limit for export
        )
        
        if format == "csv":
            # Create CSV
            output = io.StringIO()
            fieldnames = ['id', 'name', 'email', 'phone', 'company', 'country', 'region', 
                         'contact_type', 'source', 'tags', 'notes', 'created_at']
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            
            writer.writeheader()
            for contact in contacts:
                writer.writerow({
                    'id': str(contact.id),
                    'name': contact.name,
                    'email': contact.email,
                    'phone': contact.phone,
                    'company': contact.company,
                    'country': contact.country,
                    'region': contact.region,
                    'contact_type': contact.contact_type.value,
                    'source': contact.source.value,
                    'tags': ','.join(contact.tags),
                    'notes': contact.notes,
                    'created_at': contact.created_at.isoformat() if contact.created_at else ''
                })
            
            output.seek(0)
            return StreamingResponse(
                io.BytesIO(output.getvalue().encode()),
                media_type="text/csv",
                headers={"Content-Disposition": "attachment; filename=contacts.csv"}
            )
        
        else:  # JSON format
            contacts_data = []
            for contact in contacts:
                contacts_data.append({
                    'id': str(contact.id),
                    'name': contact.name,
                    'email': contact.email,
                    'phone': contact.phone,
                    'company': contact.company,
                    'country': contact.country,
                    'region': contact.region,
                    'contact_type': contact.contact_type.value,
                    'source': contact.source.value,
                    'tags': contact.tags,
                    'notes': contact.notes,
                    'created_at': contact.created_at.isoformat() if contact.created_at else None,
                    'metadata': contact.metadata
                })
            
            json_data = json.dumps(contacts_data, indent=2)
            return StreamingResponse(
                io.BytesIO(json_data.encode()),
                media_type="application/json",
                headers={"Content-Disposition": "attachment; filename=contacts.json"}
            )
        
    except Exception as e:
        logger.error(f"Error exporting contacts: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to export contacts: {str(e)}")


@router.post("/contacts/{contact_id}/score")
async def recalculate_lead_score(
    contact_id: str,
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    Recalculate lead score for a contact
    
    Manually triggers lead score recalculation for the specified contact.
    """
    try:
        contact_manager = ContactManager()
        contact = await contact_manager.get_contact(contact_id)
        
        if not contact:
            raise HTTPException(status_code=404, detail="Contact not found")
        
        # Recalculate lead score
        lead_scorer = LeadScorer()
        new_score = await lead_scorer.calculate_score(contact)
        
        # Update score
        await contact_manager.update_lead_score(contact_id, new_score)
        
        return {
            "contact_id": contact_id,
            "previous_score": contact.metadata.get("lead_score"),
            "new_score": new_score,
            "updated_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error recalculating lead score: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to recalculate lead score: {str(e)}")


@router.get("/segments")
async def list_segments(
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    List all available contact segments
    
    Returns all predefined and custom contact segments with their criteria.
    """
    try:
        segmentation_engine = SegmentationEngine()
        segments = await segmentation_engine.get_all_segments()
        
        return {
            "segments": segments,
            "total": len(segments)
        }
        
    except Exception as e:
        logger.error(f"Error listing segments: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to list segments: {str(e)}")


@router.get("/segments/{segment_id}/contacts")
async def get_segment_contacts(
    segment_id: str,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20, ge=1, le=100),
    current_user: Dict = Depends(lambda: {"user_id": "test_user"})
):
    """
    Get contacts in a specific segment
    
    Returns all contacts that match the criteria for the specified segment.
    """
    try:
        segmentation_engine = SegmentationEngine()
        contacts = await segmentation_engine.get_segment_contacts(
            segment_id,
            page=page,
            per_page=per_page
        )
        
        return contacts
        
    except Exception as e:
        logger.error(f"Error getting segment contacts: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get segment contacts: {str(e)}")

