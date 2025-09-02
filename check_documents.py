import weaviate

def check_documents():
    """Quick check for documents in Weaviate"""
    print("🔍 CHECKING DOCUMENTS IN WEAVIATE")
    print("="*50)
    
    # Connect to Weaviate
    try:
        client = weaviate.Client("http://localhost:8080")
        print("✅ Connected to Weaviate successfully!")
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return
    
    # Get all collections (like SHOW TABLES in SQL)
    print("\n📋 ALL COLLECTIONS (Tables):")
    print("-" * 30)
    schema = client.schema.get()
    collections = schema.get('classes', [])
    
    if not collections:
        print("❌ No collections found!")
        return
    
    for collection in collections:
        collection_name = collection['class']
        print(f"📁 Collection: {collection_name}")
        
        # Count objects (like SELECT COUNT(*) FROM table)
        try:
            result = client.query.aggregate(collection_name).with_meta_count().do()
            count = result['data']['Aggregate'][collection_name][0]['meta']['count']
            print(f"   📊 Total documents: {count}")
            
            # Show sample data if documents exist
            if count > 0:
                print(f"   📄 Sample data:")
                try:
                    # Get all properties for this collection
                    collection_schema = None
                    for cls in collections:
                        if cls['class'] == collection_name:
                            collection_schema = cls
                            break
                    
                    if collection_schema:
                        # Get property names
                        properties = [prop['name'] for prop in collection_schema.get('properties', [])]
                        if properties:
                            # Query with specific properties
                            sample_data = client.query.get(collection_name, properties).with_limit(3).do()
                        else:
                            # Query all properties
                            sample_data = client.query.get(collection_name, ["*"]).with_limit(3).do()
                    else:
                        sample_data = client.query.get(collection_name, ["*"]).with_limit(3).do()
                    
                    if 'data' in sample_data and 'Get' in sample_data['data'] and collection_name in sample_data['data']['Get']:
                        documents = sample_data['data']['Get'][collection_name]
                        
                        for i, doc in enumerate(documents, 1):
                            print(f"   Document {i}:")
                            for key, value in doc.items():
                                if not key.startswith('_'):  # Skip internal Weaviate fields
                                    # Truncate long values
                                    if isinstance(value, str) and len(value) > 100:
                                        value = value[:97] + "..."
                                    print(f"     {key}: {value}")
                            print()
                    else:
                        print("     (Data structure not as expected)")
                        
                except Exception as e:
                    print(f"     ❌ Error fetching sample data: {e}")
            else:
                print("   ❌ No documents found in this collection")
                
        except Exception as e:
            print(f"   ❌ Error checking collection: {e}")
        
        print("-" * 30)

if __name__ == "__main__":
    check_documents()
